import os
import json
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tqdm import tqdm

# 配置
CONFIG_FILE = "aas_config.json"
DATA_ROOT = "./dataset_raw"
METADATA_FILE = "./metadata_arxiv.jsonl"
MAX_PER_FOLDER = 3000

# 自动化学报网站配置
AAS_BASE_URL = "https://www.aas.net.cn"
AAS_SEARCH_URL = "https://www.aas.net.cn/search"  # 搜索页面

def load_config():
    """加载配置文件"""
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def sanitize_filename(name):
    """清理文件名"""
    return "".join([c for c in name if c.isalpha() or c.isdigit() or c in (' ', '-', '_', '（', '）')]).rstrip()

def get_existing_ids():
    """关键修改：读取已有的 ID，防止重复爬取"""
    existing = set()
    if os.path.exists(METADATA_FILE):
        print("📖 正在读取历史记录，构建去重集合...")
        with open(METADATA_FILE, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                try:
                    data = json.loads(line)
                    existing.add(data['id'])
                except:
                    continue
    print(f"✅ 已加载 {len(existing)} 篇历史文献，将自动跳过它们。")
    return existing

def download_pdf(url, save_path):
    """下载PDF文件"""
    if os.path.exists(save_path):
        return True, None
    
    try:
        # 使用更详细的headers
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "application/pdf,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": "https://www.aas.net.cn/"
        }
        
        response = requests.get(url, stream=True, headers=headers, timeout=60)
        
        if response.status_code == 200:
            # 检查Content-Type
            content_type = response.headers.get('content-type', '').lower()
            if not ('pdf' in content_type or 'application/octet-stream' in content_type):
                return False, f"不是PDF文件: {content_type}"
            
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            # 验证文件
            if os.path.getsize(save_path) < 1000:
                os.remove(save_path)
                return False, "文件太小，不是有效的PDF"
            
            # 检查文件头
            with open(save_path, 'rb') as f:
                header = f.read(8)
                if not header.startswith(b'%PDF-'):
                    os.remove(save_path)
                    return False, "文件头不是PDF格式"
            
            return True, None
            
        else:
            return False, f"HTTP {response.status_code}"
            
    except Exception as e:
        error_msg = str(e)
        print(f"   ❌ 下载出错: {error_msg}")
        if os.path.exists(save_path):
            os.remove(save_path)
        return False, error_msg

def extract_paper_info_from_current_page():
    """
    从当期目录页面提取论文信息
    """
    papers = []

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        r = requests.get(AAS_CURRENT_URL, headers=headers, timeout=30)
        r.raise_for_status()
        r.encoding = 'utf-8'

        soup = BeautifulSoup(r.text, "html.parser")

        # 查找所有论文链接 - 自动化学报页面中 /cn/article/doi/ 的链接是论文
        paper_links = soup.find_all("a", href=lambda x: x and "/cn/article/doi/" in x)

        print(f"📄 找到 {len(paper_links)} 个论文链接")

        for link in paper_links:
            paper_info = extract_paper_from_link(link)
            if paper_info:
                papers.append(paper_info)
                time.sleep(0.5)  # 避免过快请求

    except Exception as e:
        print(f"❌ 爬取当期目录失败: {e}")

    return papers

def extract_paper_from_link(link_elem):
    """
    从论文链接元素中提取信息
    """
    try:
        # 获取论文详情页链接
        href = link_elem.get("href")
        if not href:
            return None
        
        # 过滤掉引证文献和HTML链接，只处理真正的论文DOI链接
        if "citedby" in href or "viewType" in href or "#citedby" in href:
            return None

        paper_url = urljoin(AAS_BASE_URL, href)

        # 获取论文标题
        title = link_elem.get_text(strip=True)
        if not title or len(title) < 3:
            return None

        # 提取DOI
        doi = ""
        if "doi/" in href:
            doi = href.split("doi/")[-1].split('?')[0]  # 去掉查询参数

        # 构造PDF下载链接 - 使用正确的PDF预览URL
        pdf_url = f"https://www.aas.net.cn/cn/article/pdf/preview/{doi}.pdf"

        # 尝试从详情页获取更多信息
        detailed_info = get_paper_details(paper_url)

        paper_info = {
            "title": title,
            "doi": doi,
            "pdf_url": pdf_url,
            "paper_url": paper_url,
            **detailed_info
        }

        return paper_info

    except Exception as e:
        return None

def get_paper_details(paper_url):
    """
    从论文详情页获取详细信息
    """
    details = {
        "authors": [],
        "abstract": "",
        "publish_date": "",
        "keywords": []
    }

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        r = requests.get(paper_url, headers=headers, timeout=30)
        r.raise_for_status()
        r.encoding = 'utf-8'

        soup = BeautifulSoup(r.text, "html.parser")

        # 简化信息提取 - 只尝试基本信息
        # 注：自动化学报页面结构可能比较复杂，这里只提取标题
        
    except Exception as e:
        pass

    return details

def get_all_archive_volumes():
    """
    从过刊浏览页面获取所有年份和卷期的链接
    """
    volumes = []
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        r = requests.get(AAS_ARCHIVE_URL, headers=headers, timeout=30)
        r.raise_for_status()
        r.encoding = 'utf-8'

        soup = BeautifulSoup(r.text, "html.parser")

        # 查找所有卷期链接
        volume_links = soup.find_all("a", href=lambda x: x and "#collapse_" in x)
        
        for link in volume_links:
            year_text = link.get_text(strip=True)
            if "年" in year_text and "卷" in year_text:
                # 解析年份和卷期 - 使用更健壮的解析
                try:
                    year_part = year_text.split("年")[0].strip()
                    volume_part = year_text.split("年")[1].split("卷")[0].strip()
                    
                    # 确保只包含数字
                    year = ''.join(filter(str.isdigit, year_part))
                    volume = ''.join(filter(str.isdigit, volume_part))
                    
                    if year and volume:
                        # 构造卷期目录URL
                        volume_url = f"https://www.aas.net.cn/volume_{year}_{volume}.htm"
                        
                        volumes.append({
                            "year": int(year),
                            "volume": int(volume),
                            "url": volume_url,
                            "text": year_text
                        })
                except (ValueError, IndexError) as e:
                    print(f"   ⚠️ 解析卷期文本失败: {year_text} - {e}")
                    continue
        
        print(f"📚 找到 {len(volumes)} 个卷期")
        
    except Exception as e:
        print(f"❌ 获取卷期列表失败: {e}")
    
    return volumes

def crawl_papers_from_volume(volume_url, keyword):
    """
    从指定卷期的目录页面爬取包含关键词的论文
    """
    papers = []
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        r = requests.get(volume_url, headers=headers, timeout=30)
        r.raise_for_status()
        r.encoding = 'utf-8'

        soup = BeautifulSoup(r.text, "html.parser")

        # 查找所有论文链接
        paper_links = soup.find_all("a", href=lambda x: x and "/cn/article/doi/" in x)

        print(f"   📄 卷期页面: 找到 {len(paper_links)} 篇论文")

        for link in paper_links:
            paper_info = extract_paper_from_link(link)
            if paper_info:
                # 实时筛选包含关键词的论文
                if (keyword.lower() in paper_info['title'].lower() or 
                    any(keyword.lower() in author.lower() for author in paper_info.get('authors', [])) or
                    keyword.lower() in paper_info.get('abstract', '').lower()):
                    papers.append(paper_info)

    except Exception as e:
        print(f"   ❌ 爬取卷期失败: {e}")
    
    return papers

def crawl_all_aas_papers_by_keyword(keyword):
    """
    通过搜索页面直接搜索关键词相关论文
    """
    papers = []
    
    print(f"🔍 在搜索页面搜索关键词: '{keyword}'")
    
    try:
        # 使用POST请求搜索
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": "https://www.aas.net.cn/search"
        }
        
        # 搜索参数 - 从HTML表单分析得来
        search_data = {
            "q": keyword,  # 搜索关键词
            "searchField": "",  # 搜索所有字段
            "searchType1": "0",  # 论文元数据搜索
            "pageType": "cn",  # 中文页面
            "searchType": "0"  # 搜索类型
        }
        
        # 发送POST请求进行搜索
        response = requests.post("https://www.aas.net.cn/search", data=search_data, headers=headers, timeout=30)
        response.raise_for_status()
        response.encoding = 'utf-8'
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # 查找搜索结果中的论文链接
        paper_links = soup.find_all("a", href=lambda x: x and "/cn/article/doi/" in x and "viewType" not in x and "citedby" not in x)
        
        print(f"   📊 搜索到 {len(paper_links)} 篇相关论文")
        
        for link in paper_links:
            paper_info = extract_paper_from_link(link)
            if paper_info:
                papers.append(paper_info)
                time.sleep(0.3)  # 避免请求过快
        
    except Exception as e:
        print(f"   ❌ 搜索失败: {e}")
    
    return papers

def main():
    """
    主函数：爬取自动化学报中文论文
    """
    print("🚀 开启自动化学报中文文献爬虫...")
    print("📚 将通过搜索页面获取关键词相关论文")
    
    config = load_config()
    existing_ids = get_existing_ids()

    with open(METADATA_FILE, 'a', encoding='utf-8') as meta_f:
        
        for category_path, keywords in config.items():
            # 创建文件夹
            save_dir = os.path.join(DATA_ROOT, category_path)
            os.makedirs(save_dir, exist_ok=True)
            
            print(f"\n📁 处理分类: {category_path}")
            
            all_papers = []
            
            for keyword in keywords:
                print(f"\n🔍 开始全库搜索关键词: '{keyword}'")
                
                # 从所有卷期中搜索相关论文
                papers = crawl_all_aas_papers_by_keyword(keyword)
                all_papers.extend(papers)
                
                print(f"   📊 关键词'{keyword}'共找到 {len(papers)} 篇相关论文")
            
            # 去重：同一分类中可能有重复论文
            unique_papers = {}
            for paper in all_papers:
                if paper['doi'] and paper['doi'] not in unique_papers:
                    unique_papers[paper['doi']] = paper
                elif not paper['doi']:
                    unique_papers[paper['title']] = paper
            
            print(f"\n🔄 去重后共 {len(unique_papers)} 篇论文")
            
            new_papers_count = 0
            
            # 遍历论文
            for paper in unique_papers.values():
                # 生成唯一ID
                paper_id = f"aas_cn_{paper['doi'].replace('/', '_').replace('.', '_')}" if paper['doi'] else f"aas_cn_{abs(hash(paper['title']))}"

                # === 核心逻辑：去重判断 ===
                if paper_id in existing_ids:
                    continue
                
                # 到了这里，说明是新论文
                print(f"   🆕 发现新文献: {paper['title'][:50]}...")
                
                try:
                    clean_title = sanitize_filename(paper['title'])[:80]
                    filename = f"{paper_id}_{clean_title}.pdf"
                    local_path = os.path.join(save_dir, filename)

                    meta_data = {
                        "id": paper_id,
                        "doi": paper['doi'],
                        "title": paper['title'],
                        "authors": paper.get('authors', []),
                        "abstract": paper.get('abstract', ''),
                        "publish_date": paper.get('publish_date', ''),
                        "categories": ["自动化学报", "自动化", "控制理论"],
                        "user_category_path": category_path,
                        "keyword_trigger": keywords,
                        "pdf_url": paper['pdf_url'],
                        "local_path": local_path,
                        "source": "aas_journal_cn"
                    }

                    success, error_msg = download_pdf(paper['pdf_url'], local_path)
                    
                    # 记录下载状态和错误信息
                    meta_data["download_status"] = "success" if success else "failed"
                    if error_msg:
                        meta_data["download_error"] = error_msg
                    meta_data["download_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    
                    # 无论下载是否成功，都写入metadata
                    meta_f.write(json.dumps(meta_data, ensure_ascii=False) + "\n")
                    meta_f.flush()
                    
                    # 记得把新 ID 加入集合，防止重复
                    existing_ids.add(paper_id)
                    
                    if success:
                        new_papers_count += 1
                        print(f"   ✅ 下载成功")
                    else:
                        print(f"   ⚠️ 论文已记录但下载失败，将稍后重试")
                        
                except Exception as e:
                    print(f"   ⚠️ 处理出错: {e}")
            
            if new_papers_count == 0:
                print(f"   ✅ 该分类无新增文献。")
            else:
                print(f"   ⬇️ 本轮新增下载: {new_papers_count} 篇。")

if __name__ == "__main__":
    main()