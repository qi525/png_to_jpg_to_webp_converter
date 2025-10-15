import os
import time
from pathlib import Path
from PIL import Image
from loguru import logger
from collections import defaultdict

# 配置loguru日志
# 注意：为了区分，日志文件名中增加了_webp_
logger.add("conversion_log_webp_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

# 重构/优化记录：
# 1. 任务切换：从 PNG->JPG 切换到 JPG->WEBP。难度系数：2
# 2. 输出路径隔离：新建子文件夹 "jpg转换webp" 存放转换结果。难度系数：2
# 3. WEBP转换优化：使用 quality=85 和 minimize_size=True 优化 WebP 输出。难度系数：3

def convert_jpg_to_webp(folder_path: str, logger_obj=logger):
    """
    遍历指定文件夹，将所有JPG图片转换为WEBP格式。
    原文件保留，新文件放入子文件夹 "jpg转换webp" 中，并以时间戳命名。
    
    Args:
        folder_path (str): 包含图片的文件夹路径。
        logger_obj: loguru logger 对象（隐性注入）。
        
    Returns:
        tuple: (success_count, failure_count, total_conversion_time)
    """
    
    path = Path(folder_path)
    if not path.is_dir():
        logger_obj.error(f"指定的路径不是一个有效的文件夹: {folder_path}")
        return 0, 0, 0.0

    # 定义并创建输出子文件夹
    OUTPUT_SUBFOLDER = "jpg转换webp"
    output_dir = path / OUTPUT_SUBFOLDER
    output_dir.mkdir(exist_ok=True)
    
    # 初始化计数器和计时器
    total_files_to_check = 0
    jpg_files_found = 0 # 现在计数的是 JPG 文件
    success_count = 0
    failure_count = 0
    total_conversion_time = 0.0 
    
    # 图片格式计数器
    image_counts = defaultdict(int)
    
    # 第一次遍历：统计所有文件类型和要处理的JPG文件总数
    all_files = list(path.iterdir())
    for file_path in all_files:
        total_files_to_check += 1
        
        # 排除文件夹和输出子文件夹
        if file_path.is_dir() and file_path.name != OUTPUT_SUBFOLDER:
            continue
            
        suffix = file_path.suffix.lower()
        
        # 假设常见的图片格式后缀
        if suffix in ['.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tiff']:
            image_counts[suffix] += 1
            # 兼容 .jpg 和 .jpeg
            if suffix in [".jpg", ".jpeg"]:
                jpg_files_found += 1

    logger_obj.info("--- JPG to WEBP 转换任务开始 ---")
    logger_obj.info(f"目标文件夹: {folder_path}")
    
    # 打印各种格式图片数量
    logger_obj.info("--- 原文件格式检测结果 ---")
    if image_counts:
        for suffix, count in image_counts.items():
            logger_obj.info(f"  - {suffix.upper()} 格式图片数量: {count} 个")
    else:
        logger_obj.warning("未检测到常见图片格式文件。")
        
    logger_obj.info("--- 任务预估 ---")
    logger_obj.info(f"文件夹内总文件数: {total_files_to_check}")
    logger_obj.info(f"预计需要转换的JPG图片数量: {jpg_files_found} 个")
    logger_obj.info(f"转换后的WEBP文件将存入: {output_dir.resolve()}")
    
    # 第二次遍历：执行转换操作
    current_count = 0
    for file_path in all_files:
        if file_path.suffix.lower() in [".jpg", ".jpeg"]:
            current_count += 1
            original_name = file_path.name
            
            # 根据文件修改时间生成前缀
            timestamp = os.path.getmtime(file_path)
            date_prefix = time.strftime("%Y_%m_%d_%H%M%S", time.localtime(timestamp))
            
            # 组合新的文件名: [日期前缀]_[原始文件名].webp
            # 使用 replace 去除原始文件名中的后缀（兼容 .jpg 和 .jpeg）
            base_name = original_name.rsplit('.', 1)[0]
            new_file_name = f"{date_prefix}_{base_name}.webp"
            
            # 输出路径指向新的子文件夹
            webp_path = output_dir / new_file_name
            new_name = new_file_name
            
            # 实时预览日志
            logger_obj.info(f"[{current_count}/{jpg_files_found}] 正在处理: {original_name}")

            # 记录单张图片转换开始时间（包含I/O读取）
            start_time = time.time() 

            try:
                # 检查新文件是否已存在，避免重复转换
                if webp_path.exists():
                    logger_obj.warning(f"跳过：目标WEBP文件已存在于 {OUTPUT_SUBFOLDER} 中: {new_name}")
                    success_count += 1 
                    continue
                
                # 打开图片 (I/O 读取)
                img = Image.open(file_path)
                
                # JPG 文件通常是 RGB 模式，无需处理透明度
                # 确保格式正确
                img = img.convert('RGB')
                
                # 保存为WEBP
                img.save(
                    webp_path, 
                    format="webp", 
                    quality=85,    # WebP 质量，默认 85
                    minimize_size=True # 尝试优化文件大小
                )
                
                # 记录单张图片转换结束时间
                end_time = time.time()
                elapsed_time = end_time - start_time
                total_conversion_time += elapsed_time # 累加总转换耗时
                
                logger_obj.success(f"成功转换并保存到 {OUTPUT_SUBFOLDER}: {original_name} -> {new_name} (耗时: {elapsed_time:.4f}s)")
                success_count += 1
                
            except Exception as e:
                # 记录失败结束时间，但不计入总转换时间
                end_time = time.time() 
                failure_count += 1
                logger_obj.error(f"转换失败: {original_name}。错误详情: {e}")

    # 总结日志
    logger_obj.info("--- JPG to WEBP 转换任务结束 ---")
    logger_obj.info(f"总数量（预计要处理的JPG数）: {jpg_files_found}")
    logger_obj.info(f"成功数量: {success_count}")
    logger_obj.info(f"失败数量: {failure_count}")
    logger_obj.info(f"所有成功转换的总耗时: {total_conversion_time:.2f}s")
    
    # 异常警报
    if failure_count > 0:
        logger_obj.error(f"任务完成但存在异常警报：{failure_count} 个文件转换失败。请查看日志文件。")
    
    # 返回结果，新增总耗时
    return success_count, failure_count, total_conversion_time


# --- 主运行块：新增全局计时 ---
if __name__ == "__main__":
    
    # 计时器 A点：记录整个任务的启动时间
    program_start_time = time.time()
    
    # 使用上次的文件夹路径
    TARGET_FOLDER = r"C:\Users\SNOW\Documents\Russian Fishing 4\Screenshots"
    
    # 执行转换
    success, failure, total_conv_time = convert_jpg_to_webp(TARGET_FOLDER)
    
    # 计时器 B点：记录整个任务的结束时间
    program_end_time = time.time()
    
    # 计算整个程序运行的总耗时
    program_total_time = program_end_time - program_start_time
    
    # 计算平均转换时间
    avg_conv_time = total_conv_time / success if success > 0 else 0.0

    # 最终结果输出
    print("\n" + "="*40)
    print("           任务总结")
    print("="*40)
    print(f"**总运行时间**: {program_total_time:.2f}s (从程序启动到结束)")
    print("-" * 40)
    print(f"目标文件夹: {TARGET_FOLDER}")
    print(f"成功转换数: {success}")
    print(f"失败数: {failure}")
    print(f"新文件保存位置: {TARGET_FOLDER}\jpg转换webp")
    print(f"所有成功转换的总耗时: {total_conv_time:.2f}s")
    print(f"**单张图片平均转换时间**: {avg_conv_time:.4f}s")
    print(f"\n详细日志已输出到当前目录下的 'conversion_log_webp_*.log' 文件中。")