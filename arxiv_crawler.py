import os
import json
import time
import arxiv
import requests
from tqdm import tqdm

# 配置
CONFIG_FILE = "arxiv_config.json"
DATA_ROOT = "./dataset_raw"
METADATA_FILE = "./metadata_arxiv.jsonl"

def load_config():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def sanitize_filename(name):
    return "".join([c for c in name if c.isalpha() or c.isdigit() or c in (' ', '-', '_')]).rstrip()

def get_existing_ids():
    """关键修改：读取已有的 ID，防止重复爬取"""
    existing = set()
    if os.path.exists(METADATA_FILE):
        print(" 正在读取历史记录，构建去重集合...")
        with open(METADATA_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    data = json.loads(line)
                    existing.add(data['id'])
                except:
                    continue
    print(f"✅ 已加载 {len(existing)} 篇历史文献，将自动跳过它们。")
    return existing

def download_pdf(url, save_path):
    if os.path.exists(save_path): 
        return True, None
    try:
        response = requests.get(url, stream=True, timeout=30)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=1024):
                    f.write(chunk)
            return True, None
    except Exception as e:
        error_msg = str(e)
        print(f"   ❌ 下载出错: {error_msg}")
        if os.path.exists(save_path): 
            os.remove(save_path)
        return False, error_msg
    return False, "Unknown error"

def main():
    config = load_config()
    
    # 1. 获取已存在的 ID 集合
    existing_ids = get_existing_ids()
    
    client = arxiv.Client(
        page_size=50,
        delay_seconds=3.0,
        num_retries=3
    )

    with open(METADATA_FILE, 'a', encoding='utf-8') as meta_f:
        
        for category_path, keywords in config.items():
            # 创建文件夹
            save_dir = os.path.join(DATA_ROOT, category_path)
            os.makedirs(save_dir, exist_ok=True)
            
            for keyword in keywords:
                print(f"\n🔍 检查关键词: '{keyword}' (分类: {category_path})")
                
                search = arxiv.Search(
                    query=keyword,
                    max_results=1000,  # 提高到1000，支持更多搜索结果
                    sort_by=arxiv.SortCriterion.Relevance
                )

                # 获取搜索结果生成器
                results_gen = client.results(search)
                
                new_papers_count = 0
                
                # 2. 遍历搜索结果
                for paper in results_gen:
                    paper_id = paper.get_short_id()

                    # === 核心逻辑：去重判断 ===
                    if paper_id in existing_ids:
                        # 如果已存在，直接忽略，不打印，不下载，不写元数据
                        continue
                    
                    # 到了这里，说明是新论文
                    print(f"   🆕 发现新文献: {paper.title[:50]}...")
                    
                    try:
                        clean_title = sanitize_filename(paper.title)[:100]
                        filename = f"{paper_id}_{clean_title}.pdf"
                        local_path = os.path.join(save_dir, filename)

                        meta_data = {
                            "id": paper_id,
                            "doi": paper.doi or "",
                            "title": paper.title,
                            "authors": [a.name for a in paper.authors],
                            "abstract": paper.summary.replace("\n", " "),
                            "publish_date": paper.published.strftime("%Y-%m-%d"),
                            "categories": paper.categories,
                            "user_category_path": category_path,
                            "keyword_trigger": keyword,
                            "pdf_url": paper.pdf_url,
                            "local_path": local_path,
                            "source": "arxiv"
                        }

                        success, error_msg = download_pdf(paper.pdf_url, local_path)
                        
                        # 记录下载状态和错误信息
                        meta_data["download_status"] = "success" if success else "failed"
                        if error_msg:
                            meta_data["download_error"] = error_msg
                        meta_data["download_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
                        
                        # 无论下载是否成功，都写入metadata
                        meta_f.write(json.dumps(meta_data, ensure_ascii=False) + "\n")
                        meta_f.flush()
                        
                        # 记得把新 ID 加入集合，防止同一个关键词搜出来的重复
                        existing_ids.add(paper_id)
                        
                        if success:
                            new_papers_count += 1
                        else:
                            print(f"   ⚠️ 论文已记录但下载失败，将稍后重试: {paper_id}")
                            
                    except Exception as e:
                        print(f"   ⚠️ 处理出错: {e}")
                
                if new_papers_count == 0:
                    print(f"   ✅ 该关键词无新增文献。")
                else:
                    print(f"   ⬇️ 本轮新增下载: {new_papers_count} 篇。")

if __name__ == "__main__":
    main()