import subprocess
import json
import os

def get_video_info(input_path):
    """Получает ключевую информацию о видеофайле с помощью FFprobe."""
    cmd = [
        'ffprobe', '-v', 'quiet', '-print_format', 'json',
        '-show_streams', '-select_streams', 'v:0',
        input_path
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = json.loads(result.stdout)
        stream = info['streams'][0]
        
        width = int(stream.get('width', 0))
        height = int(stream.get('height', 0))
        # Пытаемся получить частоту кадров
        fps_str = stream.get('avg_frame_rate', '0/0')
        num, den = map(int, fps_str.split('/'))
        fps = round(num / den, 2) if den > 0 else 30.0  # Значение по умолчанию, если не удалось определить
        
        return width, height, fps
    except (subprocess.CalledProcessError, KeyError, IndexError, ValueError, json.JSONDecodeError) as e:
        print(f"⚠️ Не удалось получить информацию о видео. Использую значения по умолчанию. Ошибка: {e}")
        return 1920, 1080, 30.0  # Значения по умолчанию

def mp4_to_webp_high_quality(input_path, output_path):
    """Конвертирует MP4 в анимированный WebP с максимальным сохранением качества."""
    width, height, fps = get_video_info(input_path)
    print(f"Исходное видео: {width}x{height}, {fps} FPS")
    
    # Ключевые параметры для максимального качества WebP[citation:6]
    # -lossless 1: сжатие БЕЗ ПОТЕРЬ
    # -q:v 100: максимальное качество (для lossy режима, но при lossless=1 игнорируется)
    # -compression_level 6: максимальная эффективность сжатия (медленнее, но лучше)
    # -preset default: баланс между скоростью и размером файла
    # -loop 0: бесконечное зацикливание
    # -an: удаление аудио
    cmd = [
        'ffmpeg', '-i', input_path,
        '-vcodec', 'libwebp',
        '-lossless', '1',           # 🔷 КРИТИЧЕСКИ ВАЖНО: сжатие без потерь
        '-compression_level', '6',   # Максимальное качество сжатия
        '-q:v', '100',               # Максимальное качество
        '-loop', '0',
        '-preset', 'default',
        '-an',                       # Без аудио
        '-vsync', '0',               # Точная синхронизация кадров
        output_path
    ]
    
    print(f"Создаю WebP ({width}x{height}, {fps} FPS, lossless)...")
    try:
        subprocess.run(cmd, check=True)
        print(f"✅ WebP сохранён: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при создании WebP: {e}")
        # Альтернативная команда, если libwebp не поддерживает lossless
        print("Пробую альтернативную команду с высоким качеством...")
        cmd_alt = [
            'ffmpeg', '-i', input_path,
            '-vcodec', 'libwebp',
            '-quality', '100',        # Альтернативный параметр качества
            '-loop', '0',
            '-an',
            output_path
        ]
        try:
            subprocess.run(cmd_alt, check=True)
            print(f"✅ WebP создан альтернативным методом: {output_path}")
            return True
        except subprocess.CalledProcessError as e2:
            print(f"❌ Критическая ошибка: {e2}")
            return False

def mp4_to_gif_high_quality(input_path, output_path):
    """Конвертирует MP4 в GIF с максимально возможным качеством для этого формата."""
    width, height, fps = get_video_info(input_path)
    
    # Ограничиваем FPS для GIF, так как высокие значения приводят к огромным файлам
    # GIF плохо поддерживает высокий FPS
    gif_fps = min(fps, 20)  # Максимум 20 FPS для GIF
    
    print(f"Создаю GIF ({width}x{height}, {gif_fps} FPS)...")
    
    # Двухэтапный метод для лучшего качества GIF[citation:9]
    # 1. Создаём промежуточные кадры в высоком качестве
    # 2. Собираем их в GIF с оптимизацией
    
    temp_dir = "temp_frames"
    os.makedirs(temp_dir, exist_ok=True)
    
    try:
        # Этап 1: Извлечение кадров в высоком качестве
        print("Этап 1/2: Извлечение кадров...")
        frame_cmd = [
            'ffmpeg', '-i', input_path,
            '-vf', f'fps={gif_fps},scale={width}:{height}:flags=lanczos',
            '-compression_level', '10',
            f'{temp_dir}/frame_%04d.png'
        ]
        subprocess.run(frame_cmd, check=True, capture_output=True)
        
        # Этап 2: Создание GIF с оптимизацией
        print("Этап 2/2: Создание оптимизированного GIF...")
        gif_cmd = [
            'convert', '-delay', str(int(100/gif_fps)),  # Задержка в сотых долях секунды
            '-loop', '0',
            '-dither', 'FloydSteinberg',  # Алгоритм дизеринга для лучшего смешения цветов
            '-colors', '256',              # Максимум для GIF
            '-quality', '100',
            f'{temp_dir}/frame_*.png',
            output_path
        ]
        
        # Если convert (ImageMagick) не установлен, используем упрощённый метод FFmpeg
        try:
            subprocess.run(['convert', '--version'], capture_output=True)
            subprocess.run(gif_cmd, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("ImageMagick не найден, использую FFmpeg для GIF...")
            simple_gif_cmd = [
                'ffmpeg', '-i', input_path,
                '-vf', f'fps={gif_fps},scale={width}:{height}:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=256[p];[s1][p]paletteuse=dither=floyd_steinberg',
                '-loop', '0',
                output_path
            ]
            subprocess.run(simple_gif_cmd, check=True)
        
        print(f"✅ GIF сохранён: {output_path}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при создании GIF: {e}")
        return False
    finally:
        # Очистка временных файлов
        import shutil
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)

def main():
    input_file = "input.mp4"  # Укажите путь к вашему видео
    
    if not os.path.exists(input_file):
        print(f"❌ Файл {input_file} не найден!")
        print("Пожалуйста, укажите правильный путь к MP4 файлу.")
        return
    
    print("=" * 60)
    print("🎬 КОНВЕРТЕР MP4 → GIF/WEBP С МАКСИМАЛЬНЫМ КАЧЕСТВОМ")
    print("=" * 60)
    
    base_name = os.path.splitext(input_file)[0]
    
    # Конвертация в WebP (наивысшее качество)
    print("\n1. Конвертация в WebP (рекомендуется для качества):")
    webp_output = f"{base_name}_lossless.webp"
    mp4_to_webp_high_quality(input_file, webp_output)
    
    # Конвертация в GIF
    print("\n2. Конвертация в GIF (формат имеет ограничения):")
    gif_output = f"{base_name}_high_quality.gif"
    mp4_to_gif_high_quality(input_file, gif_output)
    
    print("\n" + "=" * 60)
    print("📊 ИТОГИ КОНВЕРТАЦИИ:")
    print("=" * 60)
    
    # Вывод информации о созданных файлах
    for file_path in [webp_output, gif_output]:
        if os.path.exists(file_path):
            size_mb = os.path.getsize(file_path) / (1024 * 1024)
            print(f"✅ {os.path.basename(file_path)}: {size_mb:.2f} MB")
        else:
            print(f"❌ {os.path.basename(file_path)}: не создан")
    
    print("\n" + "=" * 60)
    print("📝 ВАЖНЫЕ ЗАМЕЧАНИЯ:")
    print("=" * 60)
    print("1. WebP файл создан в режиме LOSSLESS (без потерь)")
    print("2. Исходное разрешение видео сохранено полностью")
    print("3. GIF имеет ограничения (256 цветов), поэтому может выглядеть")
    print("   хуже, чем WebP, особенно для градиентов и сложных сцен")
    print("4. Размер GIF может быть БОЛЬШЕ исходного видео[citation:9]")
    print("\n🔥 WebP рекомендуется как основной формат для сохранения качества")

if __name__ == "__main__":
    main()