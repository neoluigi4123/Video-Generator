import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import subprocess
import os
import tempfile

def make_portrait_video(video_path: str, audio_path: str, output_path: str,
                        subtitles: list[tuple[str, float]], size=(1080, 1920)):
    cmd = ['ffprobe', '-v', 'quiet', '-show_entries', 'format=duration', 
           '-of', 'default=noprint_wrappers=1:nokey=1', audio_path]
    result = subprocess.run(cmd, capture_output=True, text=True)
    duration = float(result.stdout.strip())
    
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    video_duration = total_frames / fps
    
    scale = size[1] / video_height
    new_width = int(video_width * scale)
    crop_x = max(0, (new_width - size[0]) // 2)
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    temp_video = tempfile.mktemp(suffix='.mp4')
    out = cv2.VideoWriter(temp_video, fourcc, fps, size)
    
    total_output_frames = int(duration * fps)
    
    frame_count = 0
    while frame_count < total_output_frames:
        if video_duration > 0:
            video_frame_index = int((frame_count / fps) % video_duration * fps)
            cap.set(cv2.CAP_PROP_POS_FRAMES, video_frame_index)
        
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = cap.read()
        
        frame_resized = cv2.resize(frame, (new_width, size[1]))
        
        if new_width > size[0]:
            frame_cropped = frame_resized[:, crop_x:crop_x + size[0]]
        else:
            frame_cropped = np.zeros((size[1], size[0], 3), dtype=np.uint8)
            start_x = (size[0] - new_width) // 2
            frame_cropped[:, start_x:start_x + new_width] = frame_resized
        
        current_time = frame_count / fps
        current_text = ""
        subtitle_start_time = 0
        subtitle_end_time = 0
        
        for i, (text, start) in enumerate(subtitles):
            end = subtitles[i + 1][1] if i + 1 < len(subtitles) else duration
            if start <= current_time < end:
                current_text = text
                subtitle_start_time = start
                subtitle_end_time = end
                break
        
        if current_text:
            pil_image = Image.fromarray(cv2.cvtColor(frame_cropped, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(pil_image)
            
            try:
                font = ImageFont.truetype("blue_screen/font.ttf", 120)
            except:
                try:
                    font = ImageFont.truetype("arial.ttf", 120)
                except:
                    font = ImageFont.load_default()
            
            subtitle_duration = subtitle_end_time - subtitle_start_time
            time_in_subtitle = current_time - subtitle_start_time
            
            fade_duration = min(0.3, subtitle_duration / 3)
            scale_duration = min(0.2, subtitle_duration / 4)
            
            if time_in_subtitle < fade_duration:
                alpha = int(255 * (time_in_subtitle / fade_duration))
            else:
                alpha = 255
            
            if time_in_subtitle < scale_duration:
                scale_factor = 1.5 - 0.5 * (time_in_subtitle / scale_duration)
            else:
                scale_factor = 1.0
            
            scaled_font_size = int(120 * scale_factor)
            try:
                if "blue_screen/font.ttf" in str(font.path):
                    scaled_font = ImageFont.truetype("blue_screen/font.ttf", scaled_font_size)
                else:
                    scaled_font = ImageFont.truetype("arial.ttf", scaled_font_size)
            except:
                scaled_font = ImageFont.load_default()
            
            bbox = draw.textbbox((0, 0), current_text, font=scaled_font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            bounce_offset = 0
            if time_in_subtitle < scale_duration:
                bounce_offset = int(10 * np.sin(time_in_subtitle * 15))
            
            x = (size[0] - text_width) // 2
            y = (size[1] - text_height) // 2 + bounce_offset
            
            white_color = (255, 255, 255, alpha)
            black_color = (0, 0, 0, min(alpha, 200))
            
            overlay = Image.new('RGBA', pil_image.size, (0, 0, 0, 0))
            overlay_draw = ImageDraw.Draw(overlay)
            
            outline_width = 2
            for dx in range(-outline_width, outline_width + 1):
                for dy in range(-outline_width, outline_width + 1):
                    if dx != 0 or dy != 0:
                        overlay_draw.text((x + dx, y + dy), current_text, font=scaled_font, fill=black_color)
            overlay_draw.text((x, y), current_text, font=scaled_font, fill=white_color)
            
            pil_image = pil_image.convert('RGBA')
            pil_image = Image.alpha_composite(pil_image, overlay)
            pil_image = pil_image.convert('RGB')
            
            frame_cropped = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        
        out.write(frame_cropped)
        frame_count += 1
    
    cap.release()
    out.release()
    
    cmd = [
        'ffmpeg', '-y', '-i', temp_video, '-i', audio_path,
        '-c:v', 'libx264', '-c:a', 'aac', '-r', '30',
        '-map', '0:v:0', '-map', '1:a:0',
        '-shortest', output_path
    ]
    subprocess.run(cmd, check=True)

    os.remove(temp_video)

if __name__ == "__main__":
    subtitle = [(' Hello', np.float64(0.0)), (' everyone,', np.float64(0.34)), (' this', np.float64(1.36)), (' is', np.float64(1.74)), (' a', np.float64(2.06)), (' new', np.float64(2.3)), (' video', np.float64(2.72)), (' about', np.float64(3.32)), (' tech.', np.float64(3.92)), (" Don't", np.float64(5.32)), (' forget', np.float64(5.86)), (' to', np.float64(6.08)), (' like', np.float64(6.34)), (' and', np.float64(6.8)), (' subscribe', np.float64(7.12)), (' to', np.float64(7.8)), (' this', np.float64(8.48)), (' channel.', np.float64(8.74))]

    make_portrait_video("gameplay.mp4", "output.mp3", "output.mp4", subtitle)