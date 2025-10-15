import os
import time
from pathlib import Path
from PIL import Image, ImageSequence
from loguru import logger
from collections import defaultdict

# 配置loguru日志
# 注意：为了区分，日志文件名中增加了_jpg_
logger.add("conversion_log_jpg_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

# 重构/优化记录：
# 1. 文件命名优化：新增 time 导入；使用文件修改时间作为前缀 (YYYY_MM_DD_HHMMSS)。难度系数：3
# 2. 输出路径隔离：新建子文件夹 "png转换jpg" 存放转换结果。难度系数：2
# 3. 统计增强：新增 defaultdict 用于统计所有图片格式的数量。难度系数：3
# 4. 计时增强：新增 total_conversion_time 累加图片转换耗时，并在主块中计算全局耗时和平均时间。难度系数：4

def convert_png_to_jpg(folder_path: str, logger_obj=logger):
    """
    遍历指定文件夹，将所有PNG图片转换为JPG格式。
    原文件保留，新文件放入子文件夹 "png转换jpg" 中，并以时间戳命名。
    
    Args:
        folder_path (str): 包含图片的文件夹路径。
        logger_obj: loguru logger 对象（隐性注入）。
        
    Returns:
        tuple: (success_count, failure_count, total_conversion_time)
    """
    
    path = Path(folder_path)
    if not path.is_dir():
        logger_obj.error(f"指定的路径不是一个有效的文件夹: {folder_path}")
        # 返回总耗时 0
        return 0, 0, 0.0

    # 定义并创建输出子文件夹
    OUTPUT_SUBFOLDER = "png转换jpg"
    output_dir = path / OUTPUT_SUBFOLDER
    output_dir.mkdir(exist_ok=True)
    
    # 初始化计数器和计时器
    total_files_to_check = 0
    png_files_found = 0
    success_count = 0
    failure_count = 0
    # 新增计时器：累加所有图片转换的耗时
    total_conversion_time = 0.0 
    
    # 图片格式计数器
    image_counts = defaultdict(int)
    
    # 第一次遍历：统计所有文件类型和要处理的PNG文件总数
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
            if suffix == ".png":
                png_files_found += 1

    logger_obj.info("--- PNG to JPG 转换任务开始 ---")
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
    logger_obj.info(f"预计需要转换的PNG图片数量: {png_files_found} 个")
    logger_obj.info(f"转换后的JPG文件将存入: {output_dir.resolve()}")
    
    # 第二次遍历：执行转换操作
    current_count = 0
    for file_path in all_files:
        if file_path.suffix.lower() == ".png":
            current_count += 1
            original_name = file_path.name
            
            # 根据文件修改时间生成前缀
            timestamp = os.path.getmtime(file_path)
            date_prefix = time.strftime("%Y_%m_%d_%H%M%S", time.localtime(timestamp))
            
            # 组合新的文件名: [日期前缀]_[原始文件名].jpg
            base_name = original_name.replace(file_path.suffix, '')
            new_file_name = f"{date_prefix}_{base_name}.jpg"
            
            # 输出路径指向新的子文件夹
            jpg_path = output_dir / new_file_name
            new_name = new_file_name
            
            # 实时预览日志
            logger_obj.info(f"[{current_count}/{png_files_found}] 正在处理: {original_name}")

            # 记录单张图片转换开始时间（包含I/O读取）
            start_time = time.time() 

            try:
                # 检查新文件是否已存在，避免重复转换
                if jpg_path.exists():
                    logger_obj.warning(f"跳过：目标JPG文件已存在于 {OUTPUT_SUBFOLDER} 中: {new_name}")
                    success_count += 1 # 认为已存在的也算作成功
                    continue
                
                # 打开图片 (I/O 读取)
                img = Image.open(file_path)
                
                # PNG to JPG 核心改动点：处理透明度 (Alpha 通道)
                if img.mode in ('RGBA', 'LA'):
                    rgb_img = Image.new("RGB", img.size, (255, 255, 255))
                    rgb_img.paste(img, (0, 0), img)
                    img = rgb_img
                elif hasattr(img, 'is_animated') and img.is_animated:
                    img = img.convert('RGB')
                else:
                    img = img.convert('RGB')
                
                # 保存为JPG (I/O 写入)
                img.save(
                    jpg_path, 
                    format="jpeg", 
                    quality=90,
                    optimize=True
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
    logger_obj.info("--- PNG to JPG 转换任务结束 ---")
    logger_obj.info(f"总数量（预计要处理的PNG数）: {png_files_found}")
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
    success, failure, total_conv_time = convert_png_to_jpg(TARGET_FOLDER)
    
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
    print(f"新文件保存位置: {TARGET_FOLDER}\png转换jpg")
    print(f"所有成功转换的总耗时: {total_conv_time:.2f}s")
    print(f"**单张图片平均转换时间**: {avg_conv_time:.4f}s")
    print(f"\n详细日志已输出到当前目录下的 'conversion_log_jpg_*.log' 文件中。")