import os
from pathlib import Path
from PIL import Image, ImageSequence
from loguru import logger

# 配置loguru日志
logger.add("conversion_log_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

def convert_png_to_webp(folder_path: str, logger_obj=logger):
    """
    遍历指定文件夹，将所有PNG图片转换为WebP格式。
    原文件保留，新文件命名为 原文件名.webp
    
    Args:
        folder_path (str): 包含PNG图片的文件夹路径。
        logger_obj: loguru logger 对象（隐性注入）。
    """
    
    path = Path(folder_path)
    if not path.is_dir():
        logger_obj.error(f"指定的路径不是一个有效的文件夹: {folder_path}")
        return

    # 初始化计数器
    total_files_to_check = 0
    png_files_found = 0
    success_count = 0
    failure_count = 0
    
    # 第一次遍历：统计要处理的PNG文件总数（计数器实现）
    for file_path in path.iterdir():
        total_files_to_check += 1
        if file_path.suffix.lower() == ".png":
            png_files_found += 1

    logger_obj.info("--- PNG to WebP 转换任务开始 ---")
    logger_obj.info(f"目标文件夹: {folder_path}")
    logger_obj.info(f"文件夹内总文件数: {total_files_to_check}")
    logger_obj.info(f"预计需要处理的PNG图片数量: {png_files_found}")
    
    # 第二次遍历：执行转换操作
    current_count = 0
    for file_path in path.iterdir():
        if file_path.suffix.lower() == ".png":
            current_count += 1
            original_name = file_path.name
            new_name = file_path.with_suffix(".webp").name
            webp_path = file_path.with_suffix(".webp")
            
            # 实时预览日志
            logger_obj.info(f"[{current_count}/{png_files_found}] 正在处理: {original_name}")

            try:
                # 检查新文件是否已存在，避免重复转换
                if webp_path.exists():
                    logger_obj.warning(f"跳过：WebP文件已存在，未进行转换: {new_name}")
                    success_count += 1 # 认为已存在的也算作成功，因为目标已达成
                    continue
                
                # 打开图片
                img = Image.open(file_path)
                
                # 针对PNG透明度，Pillow默认能很好处理
                # 如果是动画PNG (APNG)，Pillow也支持转换，但需要额外处理
                if hasattr(img, 'is_animated') and img.is_animated:
                    # 处理动画PNG，将其转换为动画WebP
                    frames = [frame.copy() for frame in ImageSequence.Iterator(img)]
                    frames[0].save(
                        webp_path,
                        format="webp",
                        save_all=True,
                        append_images=frames[1:],
                        quality=85, # 质量参数，可调整
                        minimize_size=True
                    )
                else:
                    # 处理静态PNG
                    img.save(
                        webp_path, 
                        format="webp", 
                        quality=85, # 质量参数，可调整
                        minimize_size=True
                    )
                
                logger_obj.success(f"成功转换: {original_name} -> {new_name}")
                success_count += 1
                
            except Exception as e:
                logger_obj.error(f"转换失败: {original_name}。错误详情: {e}")
                failure_count += 1
                
    # 总结日志
    logger_obj.info("--- PNG to WebP 转换任务结束 ---")
    logger_obj.info(f"总数量（预计要处理的PNG数）: {png_files_found}")
    logger_obj.info(f"成功数量: {success_count}")
    logger_obj.info(f"失败数量: {failure_count}")
    
    # 异常警报
    if failure_count > 0:
        logger_obj.error(f"任务完成但存在异常警报：{failure_count} 个文件转换失败。请查看日志文件。")
    
    return success_count, failure_count


# --- 主运行块 ---
if __name__ == "__main__":
    # 您指定的文件夹路径
    TARGET_FOLDER = r"C:\Users\SNOW\Documents\Russian Fishing 4\Screenshots"
    
    # 执行转换
    success, failure = convert_png_to_webp(TARGET_FOLDER)
    
    # 最终结果输出（如果不是main文件则不应该有此行）
    print("\n--- 任务总结 ---")
    print(f"目标文件夹: {TARGET_FOLDER}")
    print(f"成功转换数: {success}")
    print(f"失败数: {failure}")
    print(f"详细日志已输出到当前目录下的 'conversion_log_*.log' 文件中。")

    # 根据您的要求，为了方便检查结果，自动打开日志
    # 这里只用一个简单的打开方式，实际应用中可能需要更复杂的逻辑来定位最新的日志文件
    # import subprocess
    # newest_log = sorted(Path(".").glob("conversion_log_*.log"))[-1]
    # subprocess.Popen(['notepad.exe', str(newest_log)]) # 在Windows上用notepad打开