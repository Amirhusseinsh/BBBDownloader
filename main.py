import os
import re
import shutil
import requests
import subprocess
import io
import html  
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont 
from arabic_reshaper import reshape 
from bidi.algorithm import get_display 

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, *args, **kwargs): return iterable

# =====================================================================
# Global Configuration & Canvas Parameters
# =====================================================================
FRAME_RATE = 10 
VIDEO_WIDTH = 1920
VIDEO_HEIGHT = 1080
TEMP_DIR = "bbb_temp"

CHAT_SIDEBAR_WIDTH = 420  
PRESENTATION_WIDTH = VIDEO_WIDTH - CHAT_SIDEBAR_WIDTH  

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

LINK_REGEX_PATTERN = r"https?://blue\.aut\.ac.ir/playback/presentation/2\.3/[a-f0-9]+-\d+"

FONT_PATH = "Vazir.ttf"  
FONT_SIZE_SENDER = 16
FONT_SIZE_MESSAGE = 18

if os.path.exists(FONT_PATH):
    PERSIAN_FONT_SENDER = ImageFont.truetype(FONT_PATH, FONT_SIZE_SENDER)
    PERSIAN_FONT_MESSAGE = ImageFont.truetype(FONT_PATH, FONT_SIZE_MESSAGE)
else:
    print(f"[WARNING] '{FONT_PATH}' not found! Using default font.")
    PERSIAN_FONT_SENDER = ImageFont.load_default()
    PERSIAN_FONT_MESSAGE = ImageFont.load_default()

# =====================================================================
# Spatial Vector Parsing Decoders
# =====================================================================
def parse_svg_path_cv(path_d):
    commands = re.findall(r'([MLCMLSTZSTZ])([^MLCMLSTZSTZ]*)', path_d, re.IGNORECASE)
    points = []
    for cmd, args in commands:
        if not args.strip(): continue
        coord_list = [float(x) for x in re.findall(r'[-+]?\d*\.\d+|\d+', args)]
        for i in range(0, len(coord_list) - 1, 2):
            points.append([int(coord_list[i]), int(coord_list[i+1])])
    return np.array(points, dtype=np.int32)

def clean_html_tags(text):
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text).strip()

def draw_persian_text_pil(draw, text, right_margin, y, max_w, font, color=(240, 240, 240)):
    raw_words = text.split(' ')
    lines = []
    current_line_words = []
    
    for word in raw_words:
        test_line = " ".join(current_line_words + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) > max_w:
            if current_line_words:
                lines.append(current_line_words)
                current_line_words = [word]
            else:
                lines.append([word])
                current_line_words = []
        else:
            current_line_words.append(word)
            
    if current_line_words:
        lines.append(current_line_words)
        
    current_y = y
    for line_words in lines:
        processed_tokens = []
        for word in line_words:
            if bool(re.search(r'[\u0600-\u06FF]', word)):
                processed_tokens.append(get_display(reshape(word)))
            else:
                processed_tokens.append(word)
        
        final_line_str = " ".join(processed_tokens)
        bbox = draw.textbbox((0, 0), final_line_str, font=font)
        line_w = bbox[2] - bbox[0]
        line_h = bbox[3] - bbox[1]
        actual_x = right_margin - line_w
        
        draw.text((actual_x, current_y), final_line_str, font=font, fill=color)
        current_y += line_h + 10
        
    return current_y

# =====================================================================
# Core Processing Engine
# =====================================================================
def process_bbb_link(playback_url, output_filename, enable_chat, show_names):
    print(f"\n[STARTING] Processing: {playback_url}")
    
    match = re.search(r'presentation/2\.3/([a-f0-9\-]+)', playback_url)
    if not match: return False
        
    meeting_id = match.group(1)
    base_url = f"https://blue.aut.ac.ir/presentation/{meeting_id}/"

    if os.path.exists(TEMP_DIR): shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR, exist_ok=True)

    assets_to_download = ["shapes.svg", "cursor.xml", "panzooms.xml"]
    if enable_chat:
        assets_to_download.append("slides_new.xml")
        
    print("--> Downloading structural session assets...")
    for file_name in assets_to_download:
        try:
            url = base_url + file_name
            res = requests.get(url, headers=HEADERS, stream=True, timeout=15)
            if res.status_code == 200:
                with open(os.path.join(TEMP_DIR, file_name), 'wb') as f: 
                    shutil.copyfileobj(res.raw, f)
        except Exception: pass

    print("--> Syncing core media tracks...")
    audio_local_path = os.path.join(TEMP_DIR, "webcams.webm")
    audio_downloaded = False
    for url in [base_url + "video/webcams.webm", base_url + "video/webcams.mp4"]:
        try:
            res = requests.get(url, headers=HEADERS, stream=True, timeout=60)
            if res.status_code == 200 and int(res.headers.get('Content-Length', 0)) > 50000:
                with open(audio_local_path, 'wb') as f: shutil.copyfileobj(res.raw, f)
                audio_downloaded = True; break
        except Exception: continue

    shapes_path = os.path.join(TEMP_DIR, "shapes.svg")
    if not os.path.exists(shapes_path): return False
    with open(shapes_path, 'r', encoding='utf-8') as f: svg_content = f.read()

    slides = []
    image_matches = re.findall(r'<image[^>]+id="([^"]+)"[^>]+in="([\d\.]+)"[^>]+out="([\d\.]+)"[^>]+(?:xlink:)?href="([^"]+)"', svg_content)
    downloaded_slides = {}

    for img_id, start, end, href in image_matches:
        if 'cursor' in href: continue
        if href not in downloaded_slides:
            slide_url = base_url + href
            slide_local_path = os.path.join(TEMP_DIR, f"unique_slide_{len(downloaded_slides)}.png")
            try:
                res = requests.get(slide_url, headers=HEADERS, stream=True, timeout=15)
                if res.status_code == 200:
                    with open(slide_local_path, 'wb') as f: shutil.copyfileobj(res.raw, f)
                    downloaded_slides[href] = slide_local_path
            except Exception: continue
        if href in downloaded_slides:
            slides.append({"id": img_id, "start": float(start), "end": float(end), "path": downloaded_slides[href]})

    if not slides: return False

    # Whiteboard Drawings
    print("--> Mining whiteboard vector sketches/annotations...")
    annotations = []
    canvas_blocks = re.findall(r'<g[^>]+class="canvas"[^>]+image="([^"]+)"[^>]*>(.*?)</g>\s*</g>', svg_content, re.DOTALL)
    if not canvas_blocks:
        canvas_blocks = re.findall(r'<g[^>]+id="([^"]+)"[^>]*>(.*?)</g>\s*</g>', svg_content, re.DOTALL)

    for slide_id, canvas_body in canvas_blocks:
        shape_elements = re.findall(r'<g[^>]+class="shape"[^>]+timestamp="([\d\.]+)"(.*?>.*?</g>)', canvas_body, re.DOTALL)
        for ts_str, element_body in shape_elements:
            timestamp = float(ts_str)
            undo_match = re.search(r'undo="([\d\.]+)"', element_body)
            undo_time = float(undo_match.group(1)) if undo_match else float('inf')
            
            stroke_match = re.search(r'stroke:([^;"]+)', element_body)
            color_hex = stroke_match.group(1).strip() if stroke_match else "#ff0000"
            color_bgr = (255, 0, 0)
            if color_hex.startswith('#') and len(color_hex) == 7:
                color_bgr = tuple(int(color_hex[i:i+2], 16) for i in (5, 3, 1))

            width_match = re.search(r'stroke-width:([\d\.]+)', element_body)
            stroke_width = max(1, int(float(width_match.group(1)))) if width_match else 4

            path_match = re.search(r'<path[^>]+d="([^"]+)"', element_body)
            circle_match = re.search(r'<circle[^>]+cx="([\d\.]+)"[^>]+cy="([\d\.]+)"[^>]+r="([\d\.]+)"', element_body)

            if path_match:
                pts = parse_svg_path_cv(path_match.group(1))
                if len(pts) >= 2:
                    annotations.append({"type": "path", "time": timestamp, "undo": undo_time, "slide_id": slide_id, "points": pts, "color": color_bgr, "width": stroke_width})
            elif circle_match:
                annotations.append({"type": "circle", "time": timestamp, "undo": undo_time, "slide_id": slide_id, "cx": int(float(circle_match.group(1))), "cy": int(float(circle_match.group(2))), "r": int(float(circle_match.group(3))), "color": color_bgr})

    print(f"  [OK] Extracted {len(annotations)} total active drawing objects.")

    # Cursors & Panzooms
    cursors = []; cursor_path = os.path.join(TEMP_DIR, "cursor.xml"); max_x_val, max_y_val = 1.0, 1.0
    if os.path.exists(cursor_path):
        with open(cursor_path, 'r', encoding='utf-8') as f: cursor_content = f.read()
        event_blocks = re.findall(r'<event\s+timestamp="([\d\.]+)".*?<cursor>([^<]+)</cursor>', cursor_content, re.DOTALL)
        for ts, cur_str in event_blocks:
            coords = cur_str.strip().split()
            if len(coords) == 2:
                cx, cy = float(coords[0]), float(coords[1])
                if cx < 0 or cy < 0: continue
                if cx > max_x_val: max_x_val = cx
                if cy > max_y_val: max_y_val = cy
                cursors.append({"time": float(ts), "x": cx, "y": cy})

    print(f"  [OK] Mapped {len(cursors)} cursor tracking nodes.")

    panzooms = []; panzoom_path = os.path.join(TEMP_DIR, "panzooms.xml")
    if os.path.exists(panzoom_path):
        with open(panzoom_path, 'r', encoding='utf-8') as f: pz_content = f.read()
        pz_blocks = re.findall(r'<event\s+timestamp="([\d\.]+)".*?<viewBox>([^<]+)</viewBox>', pz_content, re.DOTALL)
        for ts_str, vb_str in pz_blocks:
            vb_vals = vb_str.strip().split()
            if len(vb_vals) == 4: panzooms.append({"time": float(ts_str), "x": float(vb_vals[0]), "y": float(vb_vals[1]), "w": float(vb_vals[2]), "h": float(vb_vals[3])})

    chats = []
    chat_path = os.path.join(TEMP_DIR, "slides_new.xml")
    if enable_chat and os.path.exists(chat_path):
        with open(chat_path, 'r', encoding='utf-8') as f: chat_content = f.read()
        chat_matches = re.findall(r'<chattimeline\s+in="([\d\.]+)".*?name="([^"]+)".*?message="([^"]+)"', chat_content, re.DOTALL)
        for c_in, c_name, c_msg in chat_matches:
            chats.append({
                "time": float(c_in), "sender": clean_html_tags(c_name), "message": clean_html_tags(c_msg)
            })
        chats.sort(key=lambda x: x["time"])

    total_duration = max([s['end'] for s in slides])
    total_frames = int(total_duration * FRAME_RATE)

    if audio_downloaded:
        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{VIDEO_WIDTH}x{VIDEO_HEIGHT}', '-r', str(FRAME_RATE),
            '-i', '-', '-i', audio_local_path,
            '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-crf', '20', '-preset', 'ultrafast',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', output_filename
        ]
    else:
        ffmpeg_cmd = [
            'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{VIDEO_WIDTH}x{VIDEO_HEIGHT}', '-r', str(FRAME_RATE),
            '-i', '-', '-c:v', 'libx264', '-crf', '20', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', output_filename
        ]

    process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cursor_index = 0; panzoom_index = 0
    current_cx, current_cy = -1.0, -1.0
    current_pz = {"x": 0.0, "y": 0.0, "w": 1600.0, "h": 1200.0}

    for frame_idx in tqdm(range(total_frames), desc=f"  [RENDERING] {output_filename}", unit="frame"):
        current_time = frame_idx / FRAME_RATE
        current_slide = None
        for s in slides:
            if s['start'] <= current_time <= s['end']: current_slide = s; break
        if not current_slide: current_slide = slides[-1]
            
        slide_path = current_slide['path']
        slide_id = current_slide['id']
        
        orig_img = cv2.imread(slide_path)
        orig_h, orig_w, _ = orig_img.shape

        while panzoom_index < len(panzooms) and panzooms[panzoom_index]['time'] <= current_time:
            current_pz = panzooms[panzoom_index]; panzoom_index += 1

        for ann in annotations:
            if ann["slide_id"] == slide_id and ann["time"] <= current_time <= ann["undo"]:
                if ann["type"] == "path":
                    cv2.polylines(orig_img, [ann["points"]], isClosed=False, color=ann["color"], thickness=ann["width"], lineType=cv2.LINE_AA)
                elif ann["type"] == "circle":
                    cv2.circle(orig_img, (ann["cx"], ann["cy"]), ann["r"], color=ann["color"], thickness=-1, lineType=cv2.LINE_AA)

        pz_x, pz_y = int(max(0.0, current_pz["x"])), int(max(0.0, current_pz["y"]))
        pz_w, pz_h = int(current_pz["w"]), int(current_pz["h"])
        if pz_w <= 0 or pz_x + pz_w > orig_w: pz_w = orig_w - pz_x
        if pz_h <= 0 or pz_y + pz_h > orig_h: pz_h = orig_h - pz_y

        cropped_img = orig_img[pz_y:pz_y+pz_h, pz_x:pz_x+pz_w]
        crop_h, crop_w, _ = cropped_img.shape

        render_target_w = PRESENTATION_WIDTH if enable_chat else VIDEO_WIDTH
        aspect_ratio = crop_w / crop_h
        target_ratio = render_target_w / VIDEO_HEIGHT
        
        if aspect_ratio > target_ratio:
            new_w = render_target_w; new_h = int(render_target_w / aspect_ratio)
        else:
            new_h = VIDEO_HEIGHT; new_w = int(VIDEO_HEIGHT * aspect_ratio)
            
        resized_slide = cv2.resize(cropped_img, (new_w, new_h), interpolation=cv2.INTER_AREA)
        master_canvas = np.zeros((VIDEO_HEIGHT, VIDEO_WIDTH, 3), dtype=np.uint8)
        
        slide_start_x = CHAT_SIDEBAR_WIDTH if enable_chat else 0
        offset_x = ((render_target_w - new_w) // 2) + slide_start_x
        offset_y = (VIDEO_HEIGHT - new_h) // 2
        master_canvas[offset_y:offset_y+new_h, offset_x:offset_x+new_w] = resized_slide
        
        while cursor_index < len(cursors) and cursors[cursor_index]['time'] <= current_time:
            current_cx = cursors[cursor_index]['x']; current_cy = cursors[cursor_index]['y']; cursor_index += 1
            
        if current_cx >= 0 and current_cy >= 0:
            norm_x = current_cx / max_x_val if max_x_val > 1.0 else current_cx
            norm_y = current_cy / max_y_val if max_y_val > 1.0 else current_cy
            global_pixel_x = norm_x * orig_w
            global_pixel_y = norm_y * orig_h
            local_crop_x = global_pixel_x - pz_x
            local_crop_y = global_pixel_y - pz_y
            
            if pz_w > 0 and pz_h > 0:
                pixel_x = int((local_crop_x / pz_w) * new_w) + offset_x
                pixel_y = int((local_crop_y / pz_h) * new_h) + offset_y
                pixel_x = max(0, min(pixel_x, VIDEO_WIDTH - 1))
                pixel_y = max(0, min(pixel_y, VIDEO_HEIGHT - 1))
                cv2.circle(master_canvas, (pixel_x, pixel_y), 12, (0, 0, 255), thickness=-1, lineType=cv2.LINE_AA)
                cv2.circle(master_canvas, (pixel_x, pixel_y), 12, (0, 0, 0), thickness=3, lineType=cv2.LINE_AA)
            
        if enable_chat:
            cv2.rectangle(master_canvas, (0, 0), (CHAT_SIDEBAR_WIDTH, VIDEO_HEIGHT), (25, 28, 36), -1)
            cv2.rectangle(master_canvas, (CHAT_SIDEBAR_WIDTH - 2, 0), (CHAT_SIDEBAR_WIDTH, VIDEO_HEIGHT), (45, 52, 71), -1)
            
            pil_img = Image.fromarray(cv2.cvtColor(master_canvas, cv2.COLOR_BGR2RGB))
            pil_draw = ImageDraw.Draw(pil_img)
            
            title_reshaped = get_display(reshape("چت عمومی کلاس"))
            pil_draw.text((CHAT_SIDEBAR_WIDTH - 30 - pil_draw.textbbox((0,0), title_reshaped, font=PERSIAN_FONT_SENDER)[2], 25), title_reshaped, font=PERSIAN_FONT_SENDER, fill=(139, 195, 74))
            pil_draw.line([(20, 65), (CHAT_SIDEBAR_WIDTH - 20, 65)], fill=(45, 52, 71), width=1)

            visible_chats = [c for c in chats if c["time"] <= current_time]
            chat_y_cursor = 90
            
            for msg_node in visible_chats[-9:]:  
                if show_names:
                    sender_color = (76, 175, 80) if "استاد" in msg_node["sender"] else (33, 150, 243)
                    sender_label = msg_node["sender"].replace("(دانشجو)", "").replace("(استاد)", "")
                    sender_tokens = [get_display(reshape(tok)) if bool(re.search(r'[\u0600-\u06FF]', tok)) else tok for tok in sender_label.split(' ')]
                    reshaped_sender = " ".join(sender_tokens)
                    
                    pil_draw.text((CHAT_SIDEBAR_WIDTH - 35 - pil_draw.textbbox((0,0), reshaped_sender, font=PERSIAN_FONT_SENDER)[2], chat_y_cursor), 
                                  reshaped_sender, font=PERSIAN_FONT_SENDER, fill=sender_color)
                    chat_y_cursor += 24
                
                chat_y_cursor = draw_persian_text_pil(
                    pil_draw, msg_node["message"], right_margin=CHAT_SIDEBAR_WIDTH - 35, y=chat_y_cursor, 
                    max_w=CHAT_SIDEBAR_WIDTH - 70, font=PERSIAN_FONT_MESSAGE, color=(225, 229, 235)
                )
                chat_y_cursor += 15  

            master_canvas = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

        try:
            process.stdin.write(master_canvas.tobytes())
        except IOError: break

    process.stdin.close(); process.wait()
    if os.path.exists(TEMP_DIR): shutil.rmtree(TEMP_DIR)
    return True

# =====================================================================
# Main Process Controller
# =====================================================================
if __name__ == "__main__":
    CONFIG_FILE = "config.txt"
    input_target_file = ""

    print("\n" + "="*50)
    print("      BigBlueButton Processing Customization Menu")
    print("="*50)

    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as cfg:
            input_target_file = cfg.read().strip()
        if input_target_file and os.path.exists(input_target_file):
            print(f"[INFO] Loaded targets file dynamically from config.txt -> '{input_target_file}'")
        else:
            input_target_file = ""

    # Fallback to manual entry if configuration mapping is blank or not found
    if not input_target_file:
        input_target_file = input("--> Setup config.txt target file name manually (e.g., Concrete TA.txt): ").strip()

    if not os.path.exists(input_target_file): 
        print(f"[CRITICAL] Target reference file '{input_target_file}' not found."); exit()

    BASE_NAME = os.path.splitext(os.path.basename(input_target_file))[0]
    
    chat_input = input("--> Do you want to overlay the student Chat timeline? (y/n): ").strip().lower()
    enable_chat_flag = True if chat_input == 'y' else False
    
    show_names_flag = False
    if enable_chat_flag:
        name_input = input("--> Should the system display Student Names in chats? (y/n): ").strip().lower()
        show_names_flag = True if name_input == 'y' else False

    with open(input_target_file, "r", encoding="utf-8") as f: html_content = f.read()
    raw_urls = re.findall(LINK_REGEX_PATTERN, html_content)
    urls = []
    for u in raw_urls:
        if u not in urls: urls.append(u)
    if not urls: print("[ABORTED] No valid presentation URLs matched your RegEx."); exit()
    urls.reverse()

    print(f"\n==================================================")
    print(f" Extended Rendering Automation Engaged       ")
    print(f" Chat Sidebar UI Plugin: {'ENABLED' if enable_chat_flag else 'DISABLED'} ")
    print(f" Sender Metadata Tags: {'VISIBLE' if show_names_flag else 'HIDDEN'}    ")
    print(f" Queue Processing Load: {len(urls)} lecture links       ")
    print(f"==================================================")

    success_count = 0
    for idx, url in enumerate(urls, start=1):
        session_name = f"{BASE_NAME} S{idx:02d}.mp4"
        
        if os.path.exists(session_name) and os.path.getsize(session_name) > 5000:
            print(f"\n[⚠️ SKIPPED] '{session_name}' already exists! Moving to next session.")
            success_count += 1
            continue
            
        if process_bbb_link(url, session_name, enable_chat_flag, show_names_flag): 
            success_count += 1
        else: 
            print(f"  [QUEUE SKIPPED] Processing failed at index: {idx:02d}")
            
    print(f"\n==================================================\n All Done! [{success_count}/{len(urls)} Converted]\n==================================================")