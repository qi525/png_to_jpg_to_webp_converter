import os
from pathlib import Path
from PIL import Image, ImageSequence
from loguru import logger

# 配置loguru日志
# 注意：为了区分，日志文件名中增加了_jpg_
logger.add("conversion_log_jpg_{time:YYYYMMDD_HHmmss}.log", rotation="10 MB", level="INFO", encoding="utf-8")

# 重构/优化记录：
# 1. 核心转换逻辑从 WebP 改为 JPG，难度系数：2
# 2. 处理 PNG 转换为 JPG 时需要处理透明度问题，难度系数：4

def convert_png_to_jpg(folder_path: str, logger_obj=logger):
    """
    遍历指定文件夹，将所有PNG图片转换为JPG格式。
    原文件保留，新文件命名为 原文件名.jpg
    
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

    logger_obj.info("--- PNG to JPG 转换任务开始 ---")
    logger_obj.info(f"目标文件夹: {folder_path}")
    logger_obj.info(f"文件夹内总文件数: {total_files_to_check}")
    logger_obj.info(f"预计需要处理的PNG图片数量: {png_files_found}")
    
    # 第二次遍历：执行转换操作
    current_count = 0
    for file_path in path.iterdir():
        if file_path.suffix.lower() == ".png":
            current_count += 1
            original_name = file_path.name
            new_name = file_path.with_suffix(".jpg").name
            jpg_path = file_path.with_suffix(".jpg")
            
            # 实时预览日志
            logger_obj.info(f"[{current_count}/{png_files_found}] 正在处理: {original_name}")

            try:
                # 检查新文件是否已存在，避免重复转换
                if jpg_path.exists():
                    logger_obj.warning(f"跳过：JPG文件已存在，未进行转换: {new_name}")
                    success_count += 1 # 认为已存在的也算作成功
                    continue
                
                # 打开图片
                img = Image.open(file_path)
                
                # PNG to JPG 核心改动点：处理透明度 (Alpha 通道)
                # JPG不支持透明度。如果原图有透明度，需要将其合并到一个白色或黑色背景上。
                if img.mode in ('RGBA', 'LA'):
                    # 创建一个白色背景的RGB图像
                    rgb_img = Image.new("RGB", img.size, (255, 255, 255))
                    # 将PNG图粘贴到背景上，同时处理透明度
                    rgb_img.paste(img, (0, 0), img)
                    img = rgb_img
                # 如果是动画PNG (APNG)，JPG无法直接支持，通常只转换第一帧
                elif hasattr(img, 'is_animated') and img.is_animated:
                     # 针对动画PNG，只转换第一帧为静态JPG
                    img = img.convert('RGB')
                else:
                    # 确保它是RGB模式，准备保存为JPG
                    img = img.convert('RGB')
                
                # 保存为JPG
                img.save(
                    jpg_path, 
                    format="jpeg", # 注意：Pillow保存时使用 'jpeg'
                    quality=90,    # 质量参数，90是比较高的质量
                    optimize=True
                )
                
                logger_obj.success(f"成功转换: {original_name} -> {new_name}")
                success_count += 1
                
            except Exception as e:
                logger_obj.error(f"转换失败: {original_name}。错误详情: {e}")
                failure_count += 1
                
    # 总结日志
    logger_obj.info("--- PNG to JPG 转换任务结束 ---")
    logger_obj.info(f"总数量（预计要处理的PNG数）: {png_files_found}")
    logger_obj.info(f"成功数量: {success_count}")
    logger_obj.info(f"失败数量: {failure_count}")
    
    # 异常警报
    if failure_count > 0:
        logger_obj.error(f"任务完成但存在异常警报：{failure_count} 个文件转换失败。请查看日志文件。")
    
    return success_count, failure_count


# --- 主运行块 ---
if __name__ == "__main__":
    # 使用上次的文件夹路径
    TARGET_FOLDER = r"C:\Users\SNOW\Documents\Russian Fishing 4\Screenshots"
    
    # 执行转换
    success, failure = convert_png_to_jpg(TARGET_FOLDER)
    
    # 最终结果输出
    print("\n--- 任务总结 ---")
    print(f"目标文件夹: {TARGET_FOLDER}")
    print(f"成功转换数: {success}")
    print(f"失败数: {failure}")
    print(f"详细日志已输出到当前目录下的 'conversion_log_jpg_*.log' 文件中。")

    # 自动打开日志 (可选，根据您的要求)
    # import subprocess
    # from glob import glob
    # try:
    #     newest_log = max(glob("conversion_log_jpg_*.log"), key=os.path.getctime)
    #     subprocess.Popen(['notepad.exe', newest_log]) 
    # except ValueError:
    #     print("未找到日志文件。")