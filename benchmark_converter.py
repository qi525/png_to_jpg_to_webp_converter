import os
import time
from pathlib import Path
from PIL import Image, ImageSequence
from loguru import logger

# 配置loguru日志
# 日志文件名中增加了 _benchmark_，记录性能测试结果
logger.add("conversion_log_benchmark_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

# 重构/优化记录：
# 1. 隔离输出文件：新增 'compare' 子文件夹，并将所有生成文件保存到其中。难度系数：3
# 2. 计时器日志细化：在 process_single_file 内部更明确地记录开始和结束时间。难度系数：2
# 3. 性能计时：引入 time.time() 对每个转换过程进行计时。难度系数：4
# 4. 抽象转换：使用一个主函数处理两种模式的转换，提高代码复用性。难度系数：6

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
    处理单个文件的转换并返回性能数据。
    """
    
    # 定义输出文件的信息
    target_suffix = f".{target_format.lower()}"
    # 输出路径指向新创建的子文件夹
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

    # 计时器：记录开始时间
    start_time = time.time()
    # 记录开始时间日志
    logger_obj.debug(f"  - 转换 {original_name} 开始时间: {time.strftime('%H:%M:%S', time.localtime(start_time))}")

    try:
        img = Image.open(file_path)
        
        # --- 核心转换逻辑 ---
        if target_format.lower() == "webp":
            # WebP 转换逻辑 (支持动画)
            if hasattr(img, 'is_animated') and img.is_animated:
                frames = [frame.copy() for frame in ImageSequence.Iterator(img)]
                frames[0].save(
                    output_path, format="webp", save_all=True, 
                    append_images=frames[1:], quality=85, minimize_size=True
                )
            else:
                img.save(output_path, format="webp", quality=85, minimize_size=True)
                
        elif target_format.lower() == "jpg":
            # JPG 转换逻辑 (处理透明度，仅处理第一帧)
            if img.mode in ('RGBA', 'LA'):
                # 转换为白色背景的 RGB 图像
                rgb_img = Image.new("RGB", img.size, (255, 255, 255))
                rgb_img.paste(img, (0, 0), img)
                img = rgb_img
            elif hasattr(img, 'is_animated') and img.is_animated:
                # 只转换第一帧
                img = ImageSequence.Iterator(img).next().convert('RGB')
            else:
                # 确保是 RGB 模式
                img = img.convert('RGB')
                
            img.save(output_path, format="jpeg", quality=90, optimize=True)
            
        # --- 计时与数据收集 ---
        # 计时器：记录结束时间
        end_time = time.time()
        conversion_time = end_time - start_time
        original_size = file_path.stat().st_size
        new_size = output_path.stat().st_size
        
        # 记录结束时间日志
        logger_obj.debug(f"  - 转换 {original_name} 结束时间: {time.strftime('%H:%M:%S', time.localtime(end_time))}")
        logger_obj.debug(f"  - {target_format.upper()} 转换总耗时: {conversion_time:.4f}s")

        return {
            "status": "SUCCESS", 
            "time": conversion_time, 
            "original_size": original_size, 
            "new_size": new_size
        }
        
    except Exception as e:
        end_time = time.time() # 失败也记录结束时间
        conversion_time = end_time - start_time
        logger_obj.error(f"转换失败: {original_name} -> {new_name}。错误详情: {e}")
        return {"status": "FAILURE", "message": str(e)}


def benchmark_conversion(folder_path: str, logger_obj=logger):
    """
    遍历文件夹，比较 PNG 转 WebP 和 JPG 的转换速度和压缩率。
    """
    path = Path(folder_path)
    if not path.is_dir():
        logger_obj.error(f"指定的路径不是一个有效的文件夹: {folder_path}")
        return

    # 定义并创建输出子文件夹 'compare'
    output_dir = path / "compare"
    output_dir.mkdir(exist_ok=True)
    
    logger_obj.info(f"转换后的文件将存储在子文件夹: {output_dir.resolve()}")
    
    # 初始化计数器和总耗时
    total_png_files = 0
    webp_results = {"success": 0, "failure": 0, "total_time": 0.0, "total_original_size": 0, "total_new_size": 0}
    jpg_results = {"success": 0, "failure": 0, "total_time": 0.0, "total_original_size": 0, "total_new_size": 0}

    # 第一次遍历：统计要处理的PNG文件总数
    png_files_list = [p for p in path.iterdir() if p.suffix.lower() == ".png"]
    total_png_files = len(png_files_list)

    logger_obj.info("--- PNG 转换基准测试任务开始 ---")
    logger_obj.info(f"目标文件夹: {folder_path}")
    logger_obj.info(f"预计处理的 PNG 图片数量: {total_png_files}")
    
    current_count = 0
    # 第二次遍历：执行转换和计时
    for file_path in png_files_list:
        current_count += 1
        original_name = file_path.name
        
        logger_obj.info(f"\n[任务 {current_count}/{total_png_files}] 正在处理文件: {original_name}")

        # --- 1. PNG 转 WebP ---
        logger_obj.info(f"  -> 正在进行 WebP 转换...")
        webp_data = process_single_file(file_path, output_dir, "WEBP", logger_obj) 
        
        if webp_data["status"] == "SUCCESS":
            webp_results["success"] += 1
            webp_results["total_time"] += webp_data["time"]
            webp_results["total_original_size"] += webp_data["original_size"]
            webp_results["total_new_size"] += webp_data["new_size"]
            
            compression = (1 - webp_data["new_size"] / webp_data["original_size"]) * 100 if webp_data["original_size"] > 0 else 0
            
            logger_obj.success(
                f"  - WebP 成功。耗时: {webp_data['time']:.4f}s. "
                f"大小变化: {format_bytes(webp_data['original_size'])} -> {format_bytes(webp_data['new_size'])} ({compression:.2f}% 压缩)"
            )
        elif webp_data["status"] == "SKIP":
             webp_results["success"] += 1 # 计入成功，因为目标文件已存在
             logger_obj.warning(f"  - WebP 跳过。文件已存在。")
        else:
            webp_results["failure"] += 1
            logger_obj.error(f"  - WebP 失败。")

        # --- 2. PNG 转 JPG ---
        logger_obj.info(f"  -> 正在进行 JPG 转换...")
        jpg_data = process_single_file(file_path, output_dir, "JPG", logger_obj)
        
        if jpg_data["status"] == "SUCCESS":
            jpg_results["success"] += 1
            jpg_results["total_time"] += jpg_data["time"]
            jpg_results["total_original_size"] += jpg_data["original_size"]
            jpg_results["total_new_size"] += jpg_data["new_size"]
            
            compression = (1 - jpg_data["new_size"] / jpg_data["original_size"]) * 100 if jpg_data["original_size"] > 0 else 0
            
            logger_obj.success(
                f"  - JPG 成功。耗时: {jpg_data['time']:.4f}s. "
                f"大小变化: {format_bytes(jpg_data['original_size'])} -> {format_bytes(jpg_data['new_size'])} ({compression:.2f}% 压缩)"
            )
        elif jpg_data["status"] == "SKIP":
             jpg_results["success"] += 1 # 计入成功，因为目标文件已存在
             logger_obj.warning(f"  - JPG 跳过。文件已存在。")
        else:
            jpg_results["failure"] += 1
            logger_obj.error(f"  - JPG 失败。")

    
    # 总结性日志
    logger_obj.info("\n--- 性能测试总结 ---")
    
    # WebP 总结
    avg_webp_time = webp_results["total_time"] / webp_results["success"] if webp_results["success"] > 0 else 0
    total_webp_compression = (1 - webp_results["total_new_size"] / webp_results["total_original_size"]) * 100 if webp_results["total_original_size"] > 0 else 0
    
    logger_obj.info(f"【PNG -> WebP】")
    logger_obj.info(f"  总耗时: {webp_results['total_time']:.2f}s")
    logger_obj.info(f"  平均耗时/文件: {avg_webp_time:.4f}s")
    logger_obj.info(f"  总压缩率: {total_webp_compression:.2f}%")
    logger_obj.info(f"  成功/失败: {webp_results['success']}/{webp_results['failure']}")
    
    # JPG 总结
    avg_jpg_time = jpg_results["total_time"] / jpg_results["success"] if jpg_results["success"] > 0 else 0
    total_jpg_compression = (1 - jpg_results["total_new_size"] / jpg_results["total_original_size"]) * 100 if jpg_results["total_original_size"] > 0 else 0
    
    logger_obj.info(f"【PNG -> JPG】")
    logger_obj.info(f"  总耗时: {jpg_results['total_time']:.2f}s")
    logger_obj.info(f"  平均耗时/文件: {avg_jpg_time:.4f}s")
    logger_obj.info(f"  总压缩率: {total_jpg_compression:.2f}%")
    logger_obj.info(f"  成功/失败: {jpg_results['success']}/{jpg_results['failure']}")

    # 最终性能比较
    logger_obj.info("\n--- 性能对比结论 ---")
    if avg_webp_time > 0 and avg_jpg_time > 0:
        faster = "WebP" if avg_webp_time < avg_jpg_time else "JPG"
        logger_obj.info(f"转换速度对比：{faster} 平均速度更快。")
    
    if total_webp_compression != total_jpg_compression:
        better_compression = "WebP" if total_webp_compression > total_jpg_compression else "JPG"
        logger_obj.info(f"压缩效率对比：{better_compression} 总压缩率更高。")

    # 异常警报
    total_failure = webp_results['failure'] + jpg_results['failure']
    if total_failure > 0:
        logger_obj.error(f"任务完成但存在异常警报：总共有 {total_failure} 个文件转换失败。")
        
    return webp_results, jpg_results


# --- 主运行块 ---
if __name__ == "__main__":
    # 您指定的文件夹路径
    TARGET_FOLDER = r"C:\Users\SNOW\Documents\Russian Fishing 4\Screenshots"
    
    # 执行基准测试
    webp_res, jpg_res = benchmark_conversion(TARGET_FOLDER)
    
    # 最终结果输出
    print("\n--- 任务总结 (详细日志请查看文件) ---")
    print(f"目标文件夹: {TARGET_FOLDER}")
    print(f"转换文件已保存到子文件夹: {Path(TARGET_FOLDER) / 'compare'}")
    
    print("\n--- PNG -> WebP 结果 ---")
    print(f"成功数: {webp_res['success']}, 失败数: {webp_res['failure']}")
    print(f"总耗时: {webp_res['total_time']:.2f}s")
    
    print("\n--- PNG -> JPG 结果 ---")
    print(f"成功数: {jpg_res['success']}, 失败数: {jpg_res['failure']}")
    print(f"总耗时: {jpg_res['total_time']:.2f}s")
    
    print(f"\n详细日志已输出到当前目录下的 'conversion_log_benchmark_*.log' 文件中。")