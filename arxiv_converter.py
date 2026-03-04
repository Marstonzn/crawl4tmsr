import json
import os
import shutil
from datetime import datetime
from pathlib import Path

# === 防止 Anaconda 库冲突 ===
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# === 配置区域 ===
METADATA_FILE = "./metadata_arxiv.jsonl"
DATASET_RAW_DIR = "./dataset_raw"
CONVERTED_TEXTS_DIR = "./converted_texts"
CONVERTED_JSONL_DIR = "./converted_jsonl"
SUMMARY_FILE = "./converted_metadata/converted_summary.jsonl"
TEMP_OUTPUT_DIR = "./temp_marker_output"

def get_processed_ids_from_jsonl():
    """从转换过的JSONL文件中读取已处理的ID"""
    processed = set()
    
    # 从汇总文件中读取
    if os.path.exists(SUMMARY_FILE):
        with open(SUMMARY_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    data = json.loads(line)
                    if 'id' in data:
                        processed.add(data['id'])
                except:
                    continue
    
    # 也检查各分类目录下的JSONL文件
    for root, dirs, files in os.walk(CONVERTED_JSONL_DIR):
        for file in files:
            if file.endswith('.jsonl'):
                with open(os.path.join(root, file), 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            if 'id' in data:
                                processed.add(data['id'])
                        except:
                            continue
    
    return processed

def get_category_path_from_local_path(local_path):
    """从local_path中提取分类路径"""
    # 例如: ./dataset_raw/02_学位论文/05_可再生能源/英文/xxx.pdf
    # 需要提取: 02_学位论文/05_可再生能源/英文
    try:
        # 规范化路径
        path = Path(local_path)
        parts = path.parts
        
        # 找到 dataset_raw 的位置
        if 'dataset_raw' in parts:
            idx = parts.index('dataset_raw')
            # 获取 dataset_raw 之后的所有部分，除了最后的文件名
            category_parts = parts[idx+1:-1]
            return '/'.join(category_parts) if category_parts else 'root'
        return 'root'
    except:
        return 'root'

def ensure_directory_structure(category_path):
    """确保输出目录结构存在"""
    text_dir = os.path.join(CONVERTED_TEXTS_DIR, category_path)
    jsonl_dir = os.path.join(CONVERTED_JSONL_DIR, category_path)
    os.makedirs(text_dir, exist_ok=True)
    os.makedirs(jsonl_dir, exist_ok=True)
    return text_dir, jsonl_dir

def main():
    """主转换函数，按照dataset_raw的结构保存输出"""
    
    if shutil.which("marker_single") is None:
        print("❌ 未找到 marker_single 命令，请检查安装！")
        print("   运行: pip install marker-pdf")
        return
    
    # 读取已处理的ID
    processed_ids = get_processed_ids_from_jsonl()
    print(f"✅ 已加载 {len(processed_ids)} 个已转换的论文ID")
    
    # 读取所有元数据
    if not os.path.exists(METADATA_FILE):
        print(f"❌ 元数据文件不存在: {METADATA_FILE}")
        return
    
    # 统计信息
    total_lines = sum(1 for _ in open(METADATA_FILE, 'r', encoding='utf-8'))
    converted_count = 0
    skipped_count = 0
    failed_count = 0
    
    # 确保汇总目录存在
    os.makedirs(os.path.dirname(SUMMARY_FILE), exist_ok=True)
    
    print(f"\n📚 开始处理 {total_lines} 条元数据记录...\n")
    
    with open(METADATA_FILE, 'r', encoding='utf-8') as f_meta:
        for i, line in enumerate(f_meta, 1):
            try:
                meta = json.loads(line)
                paper_id = meta['id']
                
                # === 增量处理：跳过已转换的 ===
                if paper_id in processed_ids:
                    skipped_count += 1
                    continue
                
                print(f"[{i}/{total_lines}] 处理: {paper_id}", end=" | ")
                
                pdf_path = meta.get('local_path')
                if not pdf_path or not os.path.exists(pdf_path):
                    print(f"❌ PDF不存在")
                    failed_count += 1
                    continue
                
                # 获取分类路径
                category_path = get_category_path_from_local_path(pdf_path)
                text_dir, jsonl_dir = ensure_directory_structure(category_path)
                
                # 准备输出路径
                md_filename = f"{paper_id}.md"
                jsonl_filename = f"{category_path.replace('/', '_')}.jsonl"
                
                md_output_path = os.path.join(text_dir, md_filename)
                jsonl_output_path = os.path.join(jsonl_dir, jsonl_filename)
                
                # === 调用 marker 转换 ===
                abs_temp_dir = os.path.abspath(TEMP_OUTPUT_DIR)
                os.makedirs(abs_temp_dir, exist_ok=True)
                
                cmd = f'marker_single "{pdf_path}" --output_dir "{abs_temp_dir}"'
                ret_code = os.system(cmd)
                
                if ret_code != 0:
                    print(f"❌ Marker转换失败")
                    failed_count += 1
                    continue
                
                # 查找转换结果
                pdf_name = os.path.splitext(os.path.basename(pdf_path))[0]
                md_dir = os.path.join(abs_temp_dir, pdf_name)
                md_file_path = os.path.join(md_dir, f"{pdf_name}.md")
                
                if not os.path.exists(md_file_path):
                    print(f"❌ 输出文件不存在")
                    failed_count += 1
                    shutil.rmtree(md_dir, ignore_errors=True)
                    continue
                
                # 读取转换结果
                with open(md_file_path, 'r', encoding='utf-8') as f:
                    full_text = f.read()
                
                # === 保存转换文本 ===
                with open(md_output_path, 'w', encoding='utf-8') as f:
                    f.write(full_text)
                
                # === 保存元数据 + 文本到JSONL（用于预训练） ===
                record = {
                    "id": paper_id,
                    "title": meta.get('title', ''),
                    "authors": meta.get('authors', []),
                    "abstract": meta.get('abstract', ''),
                    "category": meta.get('user_category_path', ''),
                    "keyword_trigger": meta.get('keyword_trigger', ''),
                    "source": meta.get('source', 'arxiv'),
                    "text": f"Title: {meta.get('title', '')}\n\nAbstract: {meta.get('abstract', '')}\n\n{full_text}",
                    "converted_at": datetime.now().isoformat(),
                    "conversion_status": "success"
                }
                
                # 追加到两个位置：
                # 1. 分类JSONL文件
                with open(jsonl_output_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
                
                # 2. 汇总JSONL文件（用于全局预训练）
                with open(SUMMARY_FILE, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
                
                print(f"✅ 成功 ({len(full_text)} 字符)")
                converted_count += 1
                
                # 清理临时目录
                shutil.rmtree(md_dir, ignore_errors=True)
                
            except Exception as e:
                print(f"❌ 异常: {str(e)}")
                failed_count += 1
    
    # === 输出统计 ===
    print(f"\n{'='*70}")
    print(f"📊 转换完成统计:")
    print(f"   ✅ 新增转换: {converted_count} 篇")
    print(f"   ⏭️  跳过已转换: {skipped_count} 篇")
    print(f"   ❌ 转换失败: {failed_count} 篇")
    print(f"\n📁 输出目录结构:")
    print(f"   文本: {CONVERTED_TEXTS_DIR}/[分类路径]/")
    print(f"   JSONL: {CONVERTED_JSONL_DIR}/[分类路径]/")
    print(f"   汇总: {SUMMARY_FILE}")
    print(f"\n💡 预训练用: {SUMMARY_FILE}")
    print(f"{'='*70}\n")

if __name__ == "__main__":
    main()