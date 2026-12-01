# PRATEEP — Light of Himmapan · วิดีโอ Tutorial (How to Play)

วิดีโอแนะนำวิธีเล่น ยาวราว 4 นาทีครึ่ง (1920×1080, 30 fps, H.264 + AAC)
- ภาพทั้งหมดมาจาก**เกมจริงใน Unity**: กล้องเกม, HUD, ป้าย และเมนูจริง โดยให้บอท Autopilot เล่นแล้วอัดทีละเฟรม
- คำบรรยายบนจอเป็นภาษาไทย ส่วนคำบนปุ่ม ชื่อด่าน และป้ายในเกมเป็นภาษาอังกฤษตามในเกม
- ตัดต่อใน Blender Video Sequence Editor
- สอนครบทั้ง 3 ด่านพร้อมเฉลยทุกพัซเซิล ช่วงที่เป็นแค่การเดินทางเร่งเป็น x2

## ไฟล์หลัก
| ไฟล์ | คืออะไร |
|---|---|
| `PRATEEP_Tutorial.mp4` | วิดีโอฉบับสมบูรณ์ |
| `PRATEEP_Tutorial_animatic.mp4` | ฉบับร่าง 960×540 มีรหัส cue และเวลาบนจอ ใช้ตรวจงานและเปิดดูตอนอัดเสียงพากย์ |
| `PRATEEP_Tutorial_TH.srt` | ซับไทย (ข้อความเดียวกับคำบรรยายบนจอ) ใช้อัปโหลดคู่กับวิดีโอได้ |
| `narration/VO_Script.pdf` (`.md`) | บทพากย์ 60 ประโยค พร้อมเวลาเริ่ม–จบ และเวลาที่พูดได้ยาวสุด |
| `narration/vo/` | ที่วางไฟล์เสียงพากย์ของทีม |
| `PRATEEP_Tutorial_Edit.blend` | ไทม์ไลน์ตัดต่อใน Blender (เปิดแก้ต่อได้) |
| `review/storyboard.pdf` | ภาพทุกช่วงของวิดีโอ พร้อมเวลาและคำบรรยาย |
| `review/overlay_proof.jpg` | ภาพตรวจข้อความไทยทุกประโยค |
| `rec/<take>/` | เฟรม JPG ที่อัดจากเกม (~2.4 GB) ต้องเก็บไว้ถ้าจะตัดต่อใหม่ (เช่น ตอนใส่เสียงพากย์) ลบได้เมื่อจบงาน เพราะอัดใหม่ได้ |
| `overlays/`, `build/` | ภาพซ้อน (คำบรรยาย, การ์ด, แป้นพิมพ์, callout) และไทม์ไลน์ที่สร้างอัตโนมัติ |

## ใส่เสียงพากย์ของทีม
1. เปิด `narration/VO_Script.pdf` และ `PRATEEP_Tutorial_animatic.mp4` (รหัส cue อยู่กลางจอด้านบน)
2. อัดได้ 2 แบบ
   - **ทีละประโยค**: ตั้งชื่อ `VO_01.wav`, `VO_02.wav` … ตามรหัส ระบบจะวางแต่ละไฟล์ตรงเวลาเริ่มของประโยค
   - **ไฟล์เดียวทั้งเรื่อง**: อัดขณะเปิดวิดีโอแล้วพูดตามคำบรรยาย บันทึกเป็น `VO_full.wav` (เริ่มอัดพร้อมเฟรมแรกของวิดีโอ)
   - ใช้ได้ทั้ง .wav .mp3 .m4a .flac .ogg
3. วางไฟล์ใน `narration/vo/` แล้วรัน `Tools/tutorial.sh edit --quality final` (Git Bash, ราว 15–20 นาที)
   - เพลงจะเบาลงเองขณะมีเสียงพากย์
   - ประโยคที่ยาวเกินช่วงเวลาจะมีคำเตือนใน log ให้พูดใหม่ให้กระชับขึ้น
   - ไม่ต้องอัดเกมใหม่

## ทำอย่างไร
1. **อัดจากเกม** (`Prateep/Assets/_Game/Tests/PlayMode/TutorialRecorder.cs`)
   - Unity เล่นด้วยเวลาคงที่ 1/30 วินาทีต่อเฟรม (`Time.captureDeltaTime`) และคุมให้แต่ละเฟรมใช้เวลาจริง 1/30 วินาที เพราะ title card และแถบปุ่มลัดของเกมนับเวลาจริง
   - HUD/เมนูของเกมเป็น Canvas แบบ Overlay ซึ่งไม่ติดมากับภาพจากกล้อง ตัวอัดจึงเรนเดอร์ UI แยกสองรอบบนพื้นดำและพื้นขาว คำนวณความโปร่งใสจริงของแต่ละพิกเซล แล้วซ้อนลงบนภาพเกมแบบเดียวกับบนจอจริง
   - บันทึกปุ่มที่บอทกดเทียบเท่า (W A S D / Space), event ของเกม, เสียงที่เกมเล่น และตำแหน่งบนจอของวัตถุในพัซเซิล
   - takes: `menu`, `stage1`, `stage2`, `stage3`, `fall` (ตกน้ำแล้วเกิดใหม่), `pause_restart`, `lanterns_wrong` (กดโคมผิดลำดับ), `ending`
2. **บทและภาพซ้อน** (`Tools/tutorial_script.py`, `Tools/tutorial_build.py`, `Tools/tutorial_overlays.py`)
   - ทุกช่วงของวิดีโอยึดกับ event การเล่นจริง ถ้าอัดใหม่แล้วเวลาเลื่อน ช่วงต่างๆ จะเลื่อนตามเอง
   - ข้อความไทยเรนเดอร์ด้วย Microsoft Edge แบบ headless (จัดสระ/วรรณยุกต์ซ้อนได้ถูกต้อง) ใช้ฟอนต์ Leelawadee UI คู่กับ Futura Bold ของคลาส และกรอบ Frame.png เดียวกับ UI ในเกม
3. **ตัดต่อ** (`Blender/scripts/tutorial_edit.py`)
   - ใช้เพลงและเสียงประกอบจริงของเกม วางตามเฟรมที่เกมเล่นเสียงนั้น

## สร้างใหม่ (Git Bash)
```
Tools/tutorial.sh record                    # Unity: อัดทุก take (~8 นาที) หรือ record stage2,fall เฉพาะบาง take
Tools/tutorial.sh build                     # ไทม์ไลน์ + ภาพซ้อน + .srt + บทพากย์ + storyboard (~1 นาที)
Tools/tutorial.sh edit --quality animatic   # ฉบับร่าง
Tools/tutorial.sh edit --quality final      # ฉบับจริง
```
ตัวเลือกเพิ่มเติมของ `edit`: `--no-captions` (ฉบับไม่มีคำบรรยาย), `--vo-dir <โฟลเดอร์>` (ใช้เสียงพากย์จากที่อื่น)

## เครดิต
Developed by Phathanasan Phoemthongchoochai, Jirasit Wongthumchai, Chanpum Meechoonuk, Padasai Kanpocha, Ratthaphum Ratriwang
