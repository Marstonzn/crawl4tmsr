"""
恢复脚本：重新下载失败的论文
检查metadata_arxiv.jsonl中标记为failed的论文，验证并重新下载
"""

import os
import json
import requests
from tqdm import tqdm

METADATA_FILE = "./metadata_arxiv.jsonl"
RECOVERY_LOG = "./recovery_log.jsonl"

def download_pdf(url, save_path, timeout=30):
    """下载PDF文件"""
    try:
        response = requests.get(url, stream=True, timeout=timeout)
        if response.status_code == 200:
            # 确保目录存在
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=1024):
                    if chunk:
                        f.write(chunk)
            return True, None
    except Exception as e:
        error_msg = str(e)
        return False, error_msg
    return False, "Unknown error"

def recover_failed_downloads():
    """扫描并恢复所有失败的下载"""
    
    if not os.path.exists(METADATA_FILE):
        print(f"❌ 元数据文件不存在: {METADATA_FILE}")
        return
    
    # 统计信息
    total_failed = 0
    recovered = 0
    already_success = 0
    still_failed = 0
    file_mismatch = 0
    
    failed_records = []
    already_exists = []
    
    # 1. 第一遍：识别失败的论文
    print("📋 第一步：扫描失败的下载记录...")
    with open(METADATA_FILE, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            try:
                record = json.loads(line)
                
                # 检查是否标记为失败
                download_status = record.get("download_status", "unknown")
                local_path = record.get("local_path", "")
                
                if download_status == "failed":
                    total_failed += 1
                    file_exists = os.path.exists(local_path)
                    
                    failed_records.append({
                        "line_num": line_num,
                        "record": record,
                        "file_exists": file_exists
                    })
                    
                    if file_exists:
                        file_mismatch += 1
                        print(f"   ⚠️  文件已存在但标记为failed: {record['id']} -> {local_path}")
                        
            except json.JSONDecodeError as e:
                print(f"   ❌ 行 {line_num} JSON解析失败: {e}")
                continue
    
    print(f"✅ 找到 {total_failed} 条失败记录")
    
    if not failed_records:
        print("✨ 没有失败记录，无需恢复！")
        return
    
    # 2. 第二遍：重新下载失败的论文
    print("\n📥 第二步：重新下载失败的论文...")
    
    with open(RECOVERY_LOG, 'a', encoding='utf-8') as log_f:
        for item in tqdm(failed_records, desc="恢复进度"):
            record = item['record']
            paper_id = record['id']
            local_path = record['local_path']
            pdf_url = record.get('pdf_url', '')
            
            if not pdf_url:
                print(f"   ⚠️  论文 {paper_id} 没有pdf_url字段，无法下载")
                still_failed += 1
                continue
            
            # 如果文件已存在，更新状态
            if item['file_exists']:
                record['download_status'] = 'success'
                record['recovery_action'] = 'marked_as_success_file_exists'
                recovered += 1
            else:
                # 尝试重新下载
                success, error_msg = download_pdf(pdf_url, local_path)
                
                if success:
                    record['download_status'] = 'success'
                    record['recovery_action'] = 'recovered'
                    record['recovery_time'] = __import__('time').strftime("%Y-%m-%d %H:%M:%S")
                    recovered += 1
                    print(f"   ✅ 恢复成功: {paper_id}")
                else:
                    record['download_status'] = 'failed'
                    record['download_error'] = error_msg
                    record['recovery_action'] = 'retry_failed'
                    record['recovery_time'] = __import__('time').strftime("%Y-%m-%d %H:%M:%S")
                    still_failed += 1
                    print(f"   ❌ 恢复失败: {paper_id} - {error_msg}")
            
            # 记录恢复日志
            log_f.write(json.dumps(record, ensure_ascii=False) + "\n")
            log_f.flush()
    
    # 3. 第三步：更新原metadata文件（如果有恢复成功的）
    if recovered > 0:
        print(f"\n🔄 第三步：更新元数据文件...")
        update_metadata_with_recovery(failed_records)
    
    # 打印统计信息
    print("\n" + "="*50)
    print("📊 恢复统计:")
    print(f"   总失败记录数: {total_failed}")
    print(f"   文件存在但未标记: {file_mismatch}")
    print(f"   成功恢复: {recovered}")
    print(f"   仍然失败: {still_failed}")
    print(f"   恢复日志: {RECOVERY_LOG}")
    print("="*50)

def update_metadata_with_recovery(failed_records):
    """
    更新metadata文件中恢复成功的记录
    此函数读取recovery_log，找出标记为success的记录，更新原metadata文件
    """
    # 读取recovery_log中的恢复记录
    recovered_ids = set()
    if os.path.exists(RECOVERY_LOG):
        with open(RECOVERY_LOG, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    record = json.loads(line)
                    if record.get('download_status') == 'success' and record.get('recovery_action'):
                        recovered_ids.add(record['id'])
                except:
                    continue
    
    if not recovered_ids:
        return
    
    # 读取原metadata文件并更新
    temp_file = METADATA_FILE + ".tmp"
    with open(METADATA_FILE, 'r', encoding='utf-8') as f_in, \
         open(temp_file, 'w', encoding='utf-8') as f_out:
        for line in f_in:
            try:
                record = json.loads(line)
                if record['id'] in recovered_ids:
                    # 更新为success
                    record['download_status'] = 'success'
                f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
            except:
                f_out.write(line)
    
    # 替换原文件
    os.replace(temp_file, METADATA_FILE)
    print(f"✅ 已更新 {len(recovered_ids)} 条记录到 {METADATA_FILE}")

def check_file_integrity():
    """检查metadata中的所有文件完整性"""
    print("\n🔍 检查文件完整性...")
    
    missing_files = []
    exist_files = 0
    failed_status = 0
    success_but_missing = 0
    
    with open(METADATA_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                record = json.loads(line)
                local_path = record.get('local_path', '')
                download_status = record.get('download_status', 'unknown')
                
                file_exists = os.path.exists(local_path)
                
                if download_status == 'failed':
                    failed_status += 1
                elif download_status == 'success':
                    if file_exists:
                        exist_files += 1
                    else:
                        success_but_missing += 1
                        missing_files.append({
                            'id': record['id'],
                            'local_path': local_path
                        })
                        
            except:
                continue
    
    print(f"   存在的文件: {exist_files}")
    print(f"   标记为failed的记录: {failed_status}")
    print(f"   标记为success但文件缺失: {success_but_missing}")
    
    if missing_files:
        print("\n⚠️  以下标记为success的文件实际缺失:")
        for item in missing_files[:10]:  # 只显示前10条
            print(f"      {item['id']}: {item['local_path']}")
        if len(missing_files) > 10:
            print(f"      ... 还有 {len(missing_files) - 10} 条")

if __name__ == "__main__":
    print("🚀 开启论文下载恢复模式...")
    print()
    
    # 检查完整性
    check_file_integrity()
    
    # 执行恢复
    recover_failed_downloads()
