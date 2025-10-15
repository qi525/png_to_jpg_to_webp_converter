import os
import time
from pathlib import Path
from PIL import Image, ImageSequence
from loguru import logger

# 配置loguru日志
# 日志文件名中增加了 _separate_bench_，记录分离后的性能测试结果
logger.add("conversion_log_separate_bench_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

# 重构/优化记录：
# 1. 结构重构：将通用转换逻辑 process_single_file 简化，专注于单一格式转换。难度系数：4
# 2. 任务分离：创建 convert_png_to_webp_task 和 convert_png_to_jpg_task 两个独立任务函数。难度系数：5
# 3. 独立计时：在主块中对每个独立任务进行计时，实现流程总耗时对比。难度系数：3

def format_bytes(size):
    """将字节数格式化为更易读的字符串 (KB, MB)。"""
    if size < 1024:
        return f"{size:.2f} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.2f} KB"
    else:
        return f"{size / (1024 * 1024):.2f} MB"

def process_single_file(file_path: Path, output_dir: Path, target_format: str, logger_obj):
    """
    处理单个文件的转换并返回性能数据。这个函数现在只处理指定的 target_format。
    """
    
    # 定义输出文件的信息
    target_format_lower = target_format.lower()
    target_suffix = f".{target_format_lower}"
    output_path = output_dir / file_path.with_suffix(target_suffix).name 
    original_name = file_path.name
    new_name = output_path.name
    
    # 检查新文件是否已存在，避免重复转换
    if output_path.exists():
        return {
            "status": "SKIP", 
            "message": "文件已存在，跳过转换。",
            "original_size": file_path.stat().st_size,
            "new_size": output_path.stat().st_size
        }

    start_time = time.time()
    try:
        img = Image.open(file_path) # **包含读取图片时间**
        
        # --- 核心转换逻辑（简化为单一格式） ---
        if target_format_lower == "webp":
            # WebP 转换逻辑 (支持动画)
            if hasattr(img, 'is_animated') and img.is_animated:
                frames = [frame.copy() for frame in ImageSequence.Iterator(img)]
                frames[0].save(
                    output_path, format="webp", save_all=True, 
                    append_images=frames[1:], quality=85, minimize_size=True
                )
            else:
                img.save(output_path, format="webp", quality=85, minimize_size=True)
                
        elif target_format_lower == "jpg":
            # JPG 转换逻辑 (处理透明度，仅处理第一帧)
            if img.mode in ('RGBA', 'LA'):
                rgb_img = Image.new("RGB", img.size, (255, 255, 255))
                rgb_img.paste(img, (0, 0), img)
                img = rgb_img
            elif hasattr(img, 'is_animated') and img.is_animated:
                img = ImageSequence.Iterator(img).next().convert('RGB')
            else:
                img = img.convert('RGB')
                
            img.save(output_path, format="jpeg", quality=90, optimize=True) # **包含写入图片时间**
        
        else:
             raise ValueError(f"不支持的目标格式: {target_format}")

        # --- 计时与数据收集 ---
        end_time = time.time()
        conversion_time = end_time - start_time
        original_size = file_path.stat().st_size
        new_size = output_path.stat().st_size
        
        return {
            "status": "SUCCESS", 
            "time": conversion_time, # 仅转换耗时
            "original_size": original_size, 
            "new_size": new_size
        }
        
    except Exception as e:
        logger_obj.error(f"转换失败: {original_name} -> {new_name}。错误详情: {e}")
        return {"status": "FAILURE", "message": str(e)}

def _process_conversion_task(folder_path: str, target_format: str, logger_obj=logger):
    """通用的任务处理函数，用于 WebP 和 JPG 任务。"""
    
    path = Path(folder_path)
    if not path.is_dir():
        logger_obj.error(f"指定的路径不是一个有效的文件夹: {folder_path}")
        return None, 0

    # 定义并创建输出子文件夹 'compare'
    output_dir = path / "compare"
    output_dir.mkdir(exist_ok=True)
    
    logger_obj.info(f"--- PNG -> {target_format.upper()} 转换任务开始 ---")
    logger_obj.info(f"转换后的文件将存储在子文件夹: {output_dir.resolve()}")

    results = {"success": 0, "failure": 0, "total_time": 0.0, "total_original_size": 0, "total_new_size": 0}

    # 第一次遍历：统计要处理的PNG文件总数
    png_files_list = [p for p in path.iterdir() if p.suffix.lower() == ".png"]
    total_png_files = len(png_files_list)
    logger_obj.info(f"预计处理的 PNG 图片数量: {total_png_files}")
    
    current_count = 0
    # 第二次遍历：执行转换和计时
    for file_path in png_files_list:
        current_count += 1
        original_name = file_path.name
        
        logger_obj.info(f"\n[任务 {current_count}/{total_png_files}] 正在处理文件: {original_name}")

        data = process_single_file(file_path, output_dir, target_format, logger_obj)
        
        if data["status"] == "SUCCESS":
            results["success"] += 1
            results["total_time"] += data["time"]
            results["total_original_size"] += data["original_size"]
            results["total_new_size"] += data["new_size"]
            
            compression = (1 - data["new_size"] / data["original_size"]) * 100 if data["original_size"] > 0 else 0
            
            logger_obj.success(
                f"  - {target_format.upper()} 成功。转换耗时: {data['time']:.4f}s. "
                f"大小变化: {format_bytes(data['original_size'])} -> {format_bytes(data['new_size'])} ({compression:.2f}% 压缩)"
            )
        elif data["status"] == "SKIP":
             results["success"] += 1 
             logger_obj.warning(f"  - {target_format.upper()} 跳过。文件已存在。")
        else:
            results["failure"] += 1
            logger_obj.error(f"  - {target_format.upper()} 失败。")

    
    # 总结性日志
    logger_obj.info(f"--- PNG -> {target_format.upper()} 转换任务结束 ---")
    avg_time = results["total_time"] / results["success"] if results["success"] > 0 else 0
    total_compression = (1 - results["total_new_size"] / results["total_original_size"]) * 100 if results["total_original_size"] > 0 else 0
    
    logger_obj.info(f"【总计】 成功/失败: {results['success']}/{results['failure']}")
    logger_obj.info(f"【总计】 仅转换总耗时: {results['total_time']:.2f}s")
    logger_obj.info(f"【总计】 总压缩率: {total_compression:.2f}%")
    
    return results, total_png_files

def convert_png_to_webp_task(folder_path: str, logger_obj=logger):
    return _process_conversion_task(folder_path, "WEBP", logger_obj)

def convert_png_to_jpg_task(folder_path: str, logger_obj=logger):
    return _process_conversion_task(folder_path, "JPG", logger_obj)


# --- 主运行块：独立计时和对比 ---
if __name__ == "__main__":
    # 您指定的文件夹路径
    TARGET_FOLDER = r"C:\Users\SNOW\Documents\Russian Fishing 4\Screenshots"
    
    # -----------------------------------------------------
    # 任务 1： PNG -> WebP 计时
    # -----------------------------------------------------
    webp_global_start = time.time() # WebP 计时 A点
    webp_res, webp_total = convert_png_to_webp_task(TARGET_FOLDER)
    webp_global_end = time.time()   # WebP 计时 B点
    webp_total_task_time = webp_global_end - webp_global_start
    
    # -----------------------------------------------------
    # 任务 2： PNG -> JPG 计时
    # -----------------------------------------------------
    jpg_global_start = time.time() # JPG 计时 A点
    jpg_res, jpg_total = convert_png_to_jpg_task(TARGET_FOLDER)
    jpg_global_end = time.time()   # JPG 计时 B点
    jpg_total_task_time = jpg_global_end - jpg_global_start

    # -----------------------------------------------------
    # 最终输出对比
    # -----------------------------------------------------
    
    print("\n" + "="*50)
    print("           性能对比基准测试总结")
    print("="*50)
    print(f"目标文件夹: {TARGET_FOLDER}")
    print(f"转换文件已保存到子文件夹: {Path(TARGET_FOLDER) / 'compare'}")
    print(f"待处理的 PNG 文件总数: {webp_total} 个")
    
    print("\n--- 1. PNG -> WebP 整体流程耗时 ---")
    print(f"   **流程总耗时**: {webp_total_task_time:.2f}s (包含文件I/O)")
    print(f"   成功/失败: {webp_res['success']}/{webp_res['failure']}")
    print(f"   仅转换总耗时: {webp_res['total_time']:.2f}s")
    
    print("\n--- 2. PNG -> JPG 整体流程耗时 ---")
    print(f"   **流程总耗时**: {jpg_total_task_time:.2f}s (包含文件I/O)")
    print(f"   成功/失败: {jpg_res['success']}/{jpg_res['failure']}")
    print(f"   仅转换总耗时: {jpg_res['total_time']:.2f}s")
    
    print("\n--- 最终速度对比 ---")
    if webp_total_task_time > 0 and jpg_total_task_time > 0:
        if webp_total_task_time < jpg_total_task_time:
            faster = "WebP"
            diff = (jpg_total_task_time / webp_total_task_time) * 100 - 100
        else:
            faster = "JPG"
            diff = (webp_total_task_time / jpg_total_task_time) * 100 - 100
        
        print(f"结论: {faster} 任务的**流程总耗时**更短，速度更快 (快 {diff:.2f}%)")
    
    print(f"\n详细日志已输出到当前目录下的 'conversion_log_separate_bench_*.log' 文件中。")