# PRATEEP — Light of Himmapan · Trailer

วิดีโอ Trailer ความยาว ~91 วินาที (1920×1080, 30 fps, H.264 + AAC) สร้างด้วย Blender ทั้งหมด (CG ล้วน)
ทุกเฟรมเรนเดอร์ด้วย Blender EEVEE และตัดต่อใน Blender Video Sequence Editor
ไม่มีภาพที่อัดจาก Unity อยู่ในวิดีโอ

## ไฟล์หลัก
| ไฟล์ | คืออะไร |
|---|---|
| `PRATEEP_Trailer.mp4` | วิดีโอ Trailer ฉบับสมบูรณ์ |
| `PRATEEP_Trailer_Edit.blend` | ไทม์ไลน์ตัดต่อ (VSE): ช็อต, ข้อความ, ทรานสิชัน, เพลง, เสียงประกอบ |
| `scenes/Stage1_LotusDawn.blend` ฯลฯ | ฉาก 3D ของแต่ละด่านที่ประกอบใหม่ใน Blender พร้อมกล้องของทุกช็อต (`Cam_<id>`) |
| `scenes/Titles.blend` | ฉากไตเติล: ลูกแก้วประทีปจุดไฟ, โลโก้ 3D, ฉากท้าย |
| `storyboard.jpg` | สตอรีบอร์ดทุกช็อต พร้อม timecode และข้อความบนจอ |
| `shots/*.mp4` | คลิปที่เรนเดอร์แล้วรายช็อต |
| `audio/trailer_theme.wav` | เพลงประกอบที่แต่งใหม่ |
| `review/parity_*.jpg` | ภาพเทียบมุมเดียวกัน: Blender (ซ้าย) กับเกม Unity (ขวา) |

## ทำอย่างไร
1. **ส่งออกฉากจาก Unity** (`TrailerExport.cs`)
   - ตำแหน่งโมเดลทุกชิ้น, mesh, material, แสง, ท้องฟ้า, หมอก และค่า post-process ของแต่ละด่าน
2. **บันทึกการเล่นจริง** (`TrailerRecorder.cs`)
   - บอท Autopilot เล่นผ่านทั้ง 3 ด่าน
   - บันทึกการเคลื่อนไหวทุกชิ้นที่ 60 เฟรม/วินาที: ลูกแก้ว, สะพาน, ประตูน้ำ, เรือ, โคมลอย, บั้งไฟ, ระฆัง และ event ต่างๆ
3. **ประกอบฉากใน Blender** (`Blender/scripts/trailer_scene.py`)
   - port shader ของเกม: น้ำ, ไฟ, hologram, ท้องฟ้า
   - ใส่ color grading แบบเดียวกับ URP
   - อนุภาคสร้างด้วย Geometry Nodes
   - ตรวจความเหมือนเกมด้วยภาพ parity
4. **วางกล้องและเรนเดอร์** (`trailer_shots.py`)
   - 30 ช็อต ยึดตาม event การเล่นจริง
   - ช็อต slow motion ใช้ไทม์ไลน์ 60 fps
5. **ไตเติลและฉากท้าย** (`trailer_titles.py`)
   - ใช้ฟังก์ชันสร้างโมเดลชุดเดียวกับที่ทำ asset ของเกม
6. **เพลง** (`trailer_audio.py`)
   - สังเคราะห์ด้วยเครื่องดนตรีชุดเดียวกับในเกม: ฆ้อง, ระฆัง, ระนาด, ขิม
   - 100 BPM, 38 ห้อง
   - ทุกจุดตัดลงจังหวะ
7. **ตัดต่อ** (`trailer_edit.py`)
   - ข้อความใช้ฟอนต์ Futura Bold ของคลาส
   - เสียงประกอบวางอัตโนมัติตาม event ในแต่ละช็อต

## เรนเดอร์ใหม่ (ใน Git Bash)
```
Tools/trailer.sh export          # Unity: ส่งออกฉาก
Tools/trailer.sh record          # Unity: บันทึกการเล่นของบอท
Tools/trailer.sh scene all       # Blender: ประกอบฉาก (เพิ่ม --parity เพื่อทำภาพเทียบ)
Tools/trailer.sh titles
Tools/trailer.sh audio
Tools/trailer.sh shots all --quality final
Tools/trailer.sh edit --quality final
```
ใช้ `--quality animatic` เพื่อเรนเดอร์ฉบับร่างความละเอียดต่ำ (เร็ว)

## เครดิต
Developed by Phathanasan Phoemthongchoochai, Jirasit Wongthumchai, Chanpum Meechoonuk, Padasai Kanpocha, Ratthaphum Ratriwang
