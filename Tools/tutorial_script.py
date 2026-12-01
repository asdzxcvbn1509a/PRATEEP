"""PRATEEP tutorial video: the script.

Every segment of the video in order: which recorded take it plays, from where, for how long, at what speed, and the
Thai caption cues shown over it. Each cue is also one line of the voice-over (VO_01, VO_02, ... in timeline order) that
the team records. Tools/tutorial_build.py turns this table into the timeline, the overlays, the .srt and the VO script.

Anchors: at(t) is a fixed time (seconds) in the take; ev(type, name, nth, off) is the nth event of that type whose
name contains `name`, plus `off` seconds. Segments anchored to gameplay events stay on their action when a take is
re-recorded and its timing shifts a little.

A segment plays its take from `src` to `to` (or for `dur` seconds of take time) at `speed` (2 = x2), or, with `hold`,
freezes the frame at `src` for that many seconds. A cue is (text, start, length): start is seconds from the segment's
first frame, and a cue may run on into the next segments. Text markup: [Space] is a keycap, {STRIKE THE GONG} is an
in-game English word (drawn in the game's Futura, ASCII only).
Callout targets are the puzzle objects TutorialRecorder logs (name, or name@x,z when several share it); boxes are
screen rectangles of UI items ("ui" paths from take.json) or fixed rectangles.
"""


def at(t):
    return ("at", float(t))


def ev(type_, name="", nth=0, off=0.0):
    return ("ev", type_, name, nth, float(off))


TEAM = ["Phathanasan Phoemthongchoochai", "Jirasit Wongthumchai", "Chanpum Meechoonuk", "Padasai Kanpocha",
        "Ratthaphum Ratriwang"]  # same as Blender/scripts/trailer_edit.py TEAM

CHAPTERS = {
    "intro": "เปิดเรื่อง",
    "goal": "เป้าหมายของเกม",
    "menu": "เมนูหลัก",
    "controls": "การควบคุม",
    "stage1": "ด่าน 1 Lotus Dawn",
    "stage2": "ด่าน 2 Naga River",
    "stage3": "ด่าน 3 Yi Peng Sky Temple",
    "ending": "ตอนจบ",
}

# music bed and ambience per chapter (the game's own loops, as each scene plays them)
BEDS = {
    "intro": ("menu", "amb_night"), "goal": ("menu", "amb_night"), "menu": ("menu", "amb_night"),
    "controls": ("stage1_lotus_dawn", "amb_water"), "stage1": ("stage1_lotus_dawn", "amb_water"),
    "stage2": ("stage2_naga_river", "amb_water"), "stage3": ("stage3_yi_peng", "amb_night"),
    "ending": ("ending", None),
}

CONTROLS_ROWS = [
    ("[W] [A] [S] [D]", "กลิ้งไปตามทิศ"),
    ("[↑] [←] [↓] [→]", "ใช้ปุ่มลูกศรแทนได้"),
    ("[Space]", "กระโดด (ต้องแตะพื้นอยู่)"),
    ("[R]", "เริ่มด่านใหม่"),
    ("[Esc]", "หยุดเกม / กลับเมนู"),
]

# tiles of the "what to look for" card: cropped from real frames around a logged object
ITEMS = [  # win: the best frame in that window is used (largest view of the object, no title card); t: that frame
    dict(take="stage1", target="Jewel_Blue", win=(ev("wp", "WP19"), ev("fx", "FX_Collect", 0, -0.15)),
         label="แก้วมณี: ของที่ต้องเก็บ", en="JEWEL", zoom=4.0, minw=250),
    dict(take="stage3", target="SacredFlame1", win=(ev("wp", "WP05"), ev("fx", "FX_Collect", 0, -0.15)),
         label="เปลวไฟศักดิ์สิทธิ์", en="SACRED FLAME"),
    dict(take="stage1", target="LotusSwitch", win=(ev("wp", "WP27"), ev("fx", "FX_Click", 0, -0.1)),
         label="ดอกบัว: สวิตช์", en="LOTUS SWITCH", zoom=3.0, minw=280),
    dict(take="stage2", target="HeavyPlate", win=(ev("wp", "WP05"), ev("wp", "WP06")),
         label="แผ่นกด", en="PRESSURE PLATE"),
    dict(take="stage1", target="Checkpoint@-2,39", win=(ev("wp", "WP13"), ev("fx", "FX_Checkpoint", 1, 0.5)),
         label="ตะเกียง: จุดเกิดใหม่", en="CHECKPOINT", zoom=3.4, minw=250),
    dict(take="stage1", target="Signboard@2,39", win=(ev("wp", "WP14"), ev("fx", "FX_Gong")),
         label="ป้ายไม้: คำใบ้", en="HINT SIGN"),
    dict(take="stage2", target="Player", t=at(31.47), zoom=4.0, label="บั้งไฟพญานาค", en="NAGA FIREBALL"),
    dict(take="stage3", target="NagaWell", win=(ev("fx", "FX_Collect", 0, 0.0), ev("wp", "WP07", 0, -0.05)),
         label="บ่อนาค: วาร์ปกลับ", en="NAGA WELL"),
]

TIPS = [
    "ติดตรงไหน กด [R] เริ่มด่านใหม่ได้ทันที",
    "เลือกเล่นด่านไหนก่อนก็ได้จากเมนูหลัก",
    "ตกน้ำได้ไม่จำกัด จะเกิดใหม่ที่ตะเกียงล่าสุด",
    "อ่านป้ายไม้ในฉาก ทุกพัซเซิลมีคำใบ้",
]

END_LINE = "ถึงตาคุณแล้ว ขอให้สนุกกับการจุดประทีป"

SEGMENTS = []


def seg(id_, chapter, take, src, to=None, dur=None, speed=1, hold=None, **kw):
    SEGMENTS.append(dict(id=id_, chapter=chapter, take=take, src=src, to=to, dur=dur, speed=speed, hold=hold, **kw))


# ================================================================================================= 0:00 intro
seg("intro_menu", "intro", "menu", at(0.0), dur=5.4, keys=False, sfx=False, cap="right",
    cards=[dict(card="plate", t=0.9, len=4.5)],
    cues=[("ยินดีต้อนรับสู่ {PRATEEP} เกมพัซเซิลกลิ้งลูกแก้วในป่าหิมพานต์", 1.0, 4.2)])

# ================================================================================================= goal (montage)
seg("goal_s1", "goal", "stage1", ev("fx", "FX_Gong", 0, 0.6), dur=3.6, keys=False, sfx=False, trans=("dissolve", 12),
    cues=[("ประทีปศักดิ์สิทธิ์บนยอดเขาพระสุเมรุดับลง ป่าหิมพานต์จึงจมสู่ความมืด", 0.4, 4.4)])
seg("goal_s2", "goal", "stage2", ev("wp", "WP19", 0, -0.4), dur=3.6, keys=False, sfx=False, trans=("dissolve", 10))
seg("goal_s3", "goal", "stage3", ev("fx", "FX_Correct", 1, -0.2), dur=3.8, keys=False, sfx=False, trans=("dissolve", 10),
    cues=[("คุณคือประทีป ดวงไฟดวงสุดท้าย ต้องกลิ้งผ่าน 3 ดินแดนเพื่อจุดไฟอีกครั้ง", -1.5, 4.9)])

# ================================================================================================= menu
seg("menu_hold", "menu", "menu", ev("hover", "Button_Play", 0, -0.6), hold=9.2, keys=False, cap="right",
    trans=("dissolve", 12),
    boxes=[dict(ui="MenuUI/Buttons/Button_Play", label="เริ่มจากด่านแรก", t=0.3, len=2.4),
           dict(ui=["MenuUI/Buttons/Button_Stage1LotusDawn", "MenuUI/Buttons/Button_Stage3YiPeng"],
                label="เลือกเข้าด่านได้ทันที", t=2.3, len=2.4),
           dict(ui="MenuUI/Buttons/Button_AssetGallery", label="ชมโมเดลจาก Blender", t=4.7, len=2.0),
           dict(ui="MenuUI/Buttons/Button_Quit", label="ออกจากเกม", t=6.8, len=2.4)],
    cues=[("กด {Play} เพื่อเริ่มจากด่านแรก หรือกดปุ่ม {Stage} เพื่อเข้าด่านนั้นได้ทันที", 0.3, 4.3),
          ("{Asset Gallery} ใช้ชมโมเดลที่ปั้นใน {Blender} ส่วน {Quit} คือออกจากเกม", 4.7, 4.3)])
seg("menu_play", "menu", "menu", ev("hover", "Button_Play", 0, -0.6), to=ev("scene", "Stage1", 0, 3.4), keys=False,
    cap="right", cursor=dict(button="MenuUI/Buttons/Button_Play", start=(1480, 820), arrive=0.55),
    cues=[("ลองกด {Play} แล้วเริ่มกันเลย", 0.2, 2.6)])

# ================================================================================================= controls
seg("controls_card", "controls", "stage1", at(2.7), hold=7.0, keys=False, blur=16,
    cards=[dict(card="controls", t=0.0, len=7.0)],
    cues=[("ระหว่างเล่นใช้แป้นพิมพ์อย่างเดียว ไม่ต้องใช้เมาส์", 0.4, 3.2),
          ("มาดูทีละปุ่มจากการเล่นจริงกัน", 3.8, 3.0)])
seg("controls_roll", "controls", "stage1", at(0.3), to=ev("wp", "WP05", 0, -0.3), keys=True,
    cues=[("[W] [A] [S] [D] หรือปุ่มลูกศรใช้กลิ้ง โดย [W] คือไปข้างหน้าจอ", 0.1, 2.85),
          ("กด [Space] เพื่อกระโดด ต้องแตะพื้นอยู่จึงจะกระโดดได้", 3.05, 3.55)])
seg("controls_hud", "controls", "stage1", ev("wp", "WP05", 0, -0.3), hold=8.2, keys=False,
    boxes=[dict(rect=[40, 30, 312, 76], label="ชื่อด่าน", side="r", t=0.3, len=2.6),
           dict(ui=["GameUI/HUD/Slot1", "GameUI/HUD/Slot3"], label="ช่องแก้วมณี 3 ดวง", side="r", t=1.9, len=2.6),
           dict(rect=[516, 986, 1404, 1034], label="สรุปปุ่มทั้งหมด", side="r", t=4.6, len=3.6)],
    cues=[("มุมซ้ายบนคือชื่อด่านกับช่องของที่ต้องเก็บ เก็บได้แล้วช่องจะสว่าง", 0.3, 4.2),
          ("แถบด้านล่างสรุปปุ่มทั้งหมด แล้วจะค่อยๆ จางหายไปเอง", 4.6, 3.4)])
seg("controls_fall", "controls", "fall", ev("wp", "WP05", 0, -0.2), to=ev("respawn", "", 0, 3.3), keys=True,
    callouts=[dict(target="Checkpoint@2,18", label="ตะเกียง checkpoint", t=3.7, len=2.8)],
    cues=[("ถ้ากระโดดพลาดตกน้ำก็ไม่เป็นไร", 0.4, 2.4),
          ("ประทีปจะกลับมาเกิดที่ตะเกียง {checkpoint} ดวงล่าสุด", 3.0, 3.6)])
seg("controls_pause", "controls", "pause_restart", ev("pause", "", 0, -0.7), dur=2.3, keys=True, cap="low",
    flashes=True,
    cues=[("กด [Esc] เพื่อหยุดเกมชั่วคราว", 0.2, 2.1)])
seg("controls_pause_hold", "controls", "pause_restart", ev("pause", "", 0, 1.6), hold=4.4, keys=False, cap="low",
    boxes=[dict(ui="GameUI/PausePanel/Box/Button_Resume", label="เล่นต่อ", side="r", t=0.1, len=1.4),
           dict(ui="GameUI/PausePanel/Box/Button_RestartStage", label="เริ่มด่านใหม่", side="r", t=1.5, len=1.4),
           dict(ui="GameUI/PausePanel/Box/Button_MainMenu", label="กลับเมนูหลัก", side="r", t=2.9, len=1.5)],
    cues=[("เลือก {Resume} เล่นต่อ {Restart Stage} เริ่มใหม่ หรือ {Main Menu} กลับเมนู", 0.1, 4.3)])
seg("controls_resume", "controls", "pause_restart", ev("resume", "", 0, -0.5), to=ev("scene", "", 1, 2.6), keys=True,
    flashes=True,
    cues=[("หรือกด [R] ระหว่างเล่น เพื่อเริ่มด่านนี้ใหม่ทันที", 1.8, 3.6)])
seg("controls_items", "controls", "stage1", ev("fx", "FX_Gong", 0, -1.6), hold=8.8, keys=False, blur=16,
    cards=[dict(card="items", t=0.0, len=8.8)],
    cues=[("ของที่ต้องเก็บจะลอยหมุนและเรืองแสง ส่วนดอกบัวกับแผ่นกดคือสวิตช์", 0.4, 4.0),
          ("ตะเกียงคือจุดเกิดใหม่ และป้ายไม้ในฉากจะบอกใบ้ทุกพัซเซิล", 4.6, 4.0)])

# ================================================================================================= stage 1
seg("s1_pads", "stage1", "stage1", ev("wp", "WP04", 0, -0.3), to=ev("wp", "WP14", 0, 0.5), speed=2, keys=True,
    trans=("dip", 10),
    cues=[("ด่านแรก {Lotus Dawn} สระบัวยามรุ่ง", 0.3, 2.6),
          ("กระโดดต่อกันบนใบบัว 5 ใบไปยังลานฆ้อง", 3.1, 3.0)])
seg("s1_gong", "stage1", "stage1", ev("wp", "WP14", 0, 0.5), to=ev("wp", "WP19", 0, -0.1), keys=True,
    callouts=[dict(target="Gong", label="ฆ้อง", t=0.3, len=2.0),
              dict(target="BridgePivot", label="สะพานไม้ยกขึ้น", t=2.6, len=2.8)],
    cues=[("กลิ้งชนฆ้องตามป้าย {STRIKE THE GONG}", 0.2, 2.6),
          ("สะพานไม้จะยกขึ้นจากน้ำ รอสักครู่แล้วข้ามไปยังสวน", 3.0, 4.2)])
seg("s1_blue", "stage1", "stage1", ev("wp", "WP19", 0, -0.1), to=ev("fx", "FX_Collect", 0, 1.0), keys=True,
    callouts=[dict(target="Jewel_Blue", label="แก้วสีน้ำเงิน", t=0.6, len=2.2)],
    boxes=[dict(ui=["GameUI/HUD/Slot1", "GameUI/HUD/Slot3"], label=None, t=2.9, len=1.4)],
    cues=[("เก็บแก้วมณีให้ครบ 3 ดวง ดวงแรกสีน้ำเงินอยู่ข้างทางเดิน", 0.2, 3.7)])
seg("s1_green", "stage1", "stage1", ev("fx", "FX_Collect", 0, 1.0), to=ev("fx", "FX_Collect", 1, 0.7), keys=True,
    callouts=[dict(target="Jewel_Green", label="แก้วสีเขียว บนลานสูง", t=0.4, len=2.6)],
    cues=[("ดวงที่สองสีเขียวอยู่บนลานสูงทางขวา ค่อยๆ กระโดดขึ้นทีละขั้น", 0.3, 4.4)])
seg("s1_pink", "stage1", "stage1", ev("fx", "FX_Collect", 1, 0.7), to=ev("fx", "FX_Collect", 2, 0.8), keys=True,
    callouts=[dict(target="LotusSwitch", label="ดอกบัวสีชมพู", t=0.6, len=2.2),
              dict(target="SecretBambooWall", label="กำแพงไผ่ลับ", t=3.0, len=2.0),
              dict(target="Jewel_Pink", label="แก้วสีชมพู", t=5.2, len=1.8)],
    cues=[("กลิ้งทับดอกบัวสีชมพูตามป้าย {PINK LOTUS} กำแพงไผ่ลับจะเปิดออก", 0.3, 4.3),
          ("ดวงที่สามสีชมพูซ่อนอยู่ข้างในนั้น", 4.8, 2.6)])
seg("s1_to_gate", "stage1", "stage1", ev("fx", "FX_Collect", 2, 0.8), to=ev("wp", "WP34", 0, 0.0), speed=2,
    keys=True,
    cues=[("ครบ 3 ดวงแล้ว ผนึกบนซุ้มประตูหายหมด ประตูจึงเปิด", 0.3, 3.6)])
seg("s1_altar", "stage1", "stage1", ev("wp", "WP34", 0, 0.0), to=ev("end", ""), keys=True,
    callouts=[dict(target="PrateepAltar", label="แท่นประทีป", t=1.1, len=1.9)],
    cues=[("แตะแท่นประทีปที่เจดีย์เพื่อจุดไฟ แล้วเกมจะพาไปด่านถัดไปเอง", 1.6, 4.0)])

# ================================================================================================= stage 2
seg("s2_wind", "stage2", "stage2", at(0.3), to=ev("wp", "WP05", 0, 0.6), keys=True,
    callouts=[dict(target="WindVent", label="เสาลมครุฑ", t=3.4, len=2.0)],
    cues=[("ด่าน 2 {Naga River} สายน้ำพญานาคยามสนธยา", 0.6, 2.8),
          ("กลิ้งเข้าเสาลมครุฑตามป้าย {GARUDA WIND} ลมจะยกขึ้นไปยังลานสูง", 3.6, 4.2)])
seg("s2_stone", "stage2", "stage2", ev("wp", "WP05", 0, 0.6), to=ev("wp", "WP08", 0, 0.8), keys=True,
    callouts=[dict(target="SilaStone", label="ศิลา", t=0.8, len=2.2),
              dict(target="HeavyPlate", label="แผ่นกด", t=2.4, len=2.0),
              dict(target="Floodgate", label="ประตูน้ำ", t=4.6, len=2.4)],
    cues=[("ไปอยู่หลังศิลาแล้วดันไปตามราง จนศิลาทับแผ่นกดขอบสีฟ้า", 0.2, 4.0),
          ("ประตูน้ำจะเปิดค้างไว้ ตราบที่ศิลายังทับแผ่นอยู่", 4.4, 3.1)])
seg("s2_to_river", "stage2", "stage2", ev("wp", "WP08", 0, 0.8), to=ev("wp", "WP17", 0, 0.6), speed=2, keys=True,
    callouts=[dict(target="LotusSwitch", label="ดอกบัว LOTUS", t=0.4, len=2.6)],
    cues=[("ถ้าศิลาติดหรือตกน้ำ กลิ้งทับดอกบัว {LOTUS} เพื่อเรียกศิลากลับ", 0.2, 3.8),
          ("จากนั้นผ่านประตูน้ำลงไปยังริมแม่น้ำ", 4.15, 2.5)])
seg("s2_fire", "stage2", "stage2", ev("wp", "WP17", 0, 0.6), to=ev("wp", "WP27", 0, 0.2), keys=True,
    cues=[("บั้งไฟพญานาคพุ่งขึ้นจากน้ำเป็นจังหวะ ให้สังเกตแสงเรืองใต้น้ำ", 0.6, 4.2),
          ("รอบั้งไฟพุ่งผ่านไปก่อน แล้วค่อยกระโดดข้ามหินทีละก้อน", 5.0, 3.8),
          ("ถ้าโดนบั้งไฟ จะกลับไปเริ่มที่ตะเกียงริมฝั่ง", 9.2, 3.0)])
seg("s2_barge", "stage2", "stage2", ev("wp", "WP27", 0, 0.2), to=ev("wp", "WP33", 0, 0.0), speed=2, keys=True,
    callouts=[dict(target="RoyalBarge", label="เรือสุพรรณหงส์", t=1.6, len=2.2)],
    cues=[("รอเรือสุพรรณหงส์เทียบท่า แล้วกลิ้งขึ้นเรือทางช่องราว", 0.3, 4.0),
          ("ปล่อยปุ่มไว้เฉยๆ เรือจะพาประทีปข้ามแม่น้ำไปเอง", 4.6, 3.6)])
seg("s2_bridge", "stage2", "stage2", ev("wp", "WP33", 0, 0.0), to=ev("wp", "WP38", 0, 0.0), keys=True,
    callouts=[dict(target="LotusSwitch", label="ดอกบัว", t=0.4, len=1.8),
              dict(target="DrawbridgePivot", label="สะพานนาค", t=2.6, len=3.0)],
    cues=[("กลิ้งทับดอกบัวตามป้าย {NAGA BRIDGE} สะพานนาคจะค่อยๆ ลดลงมาเชื่อมฝั่ง", 0.3, 4.8)])
seg("s2_altar", "stage2", "stage2", ev("wp", "WP38", 0, 0.0), to=ev("end", ""), keys=True,
    cues=[("ข้ามสะพานไปแตะแท่นประทีปที่ศาลนาคเพื่อผ่านด่าน", 0.3, 3.6)])

# ================================================================================================= stage 3
seg("s3_title", "stage3", "stage3", at(0.3), to=ev("wp", "WP02", 0, -0.1), keys=True,
    cues=[("ด่าน 3 {Yi Peng} วิหารลอยฟ้าคืนยี่เป็ง", 0.5, 2.6)])
seg("s3_kala", "stage3", "stage3", ev("wp", "WP02", 0, -0.1), to=ev("wp", "WP07", 0, -0.2), keys=True,
    callouts=[dict(target="Gong", label="ฆ้อง", t=0.3, len=1.4),
              dict(target="Kala", label="กะลาเริ่มจม", t=1.8, len=2.6)],
    cues=[("นาฬิกากะลา: ชนฆ้องแล้วประตูจันทร์จะเปิด และกะลาเริ่มจม", 0.2, 3.6),
          ("รีบผ่านประตูก่อนกะลาจม มีเวลาราว 7 วินาที", 3.9, 2.6)])
# straight after the first flame the well brings the orb back to the hub: the overview fits here, with 1 of 3 lit
seg("s3_well", "stage3", "stage3", ev("wp", "WP07", 0, -0.2), to=ev("wp", "WP07", 0, 0.13), keys=True)
seg("s3_hub", "stage3", "stage3", ev("wp", "WP07", 0, 0.13), hold=11.6, keys=False,
    boxes=[dict(ui=["GameUI/HUD/Slot1", "GameUI/HUD/Slot3"], label="เปลวไฟ 1 จาก 3", side="r", t=0.5, len=2.9)],
    callouts=[dict(target="Signboard@-21,27", label="ทางแห่งศรัทธา", t=3.8, len=3.4, side="ur"),
              dict(target="MuralFrame", label="โคมสามสี", t=3.8, len=3.4, side="dl"),
              dict(target="GoldenBell", label="ระฆังทองบนหอ 3 ชั้น", t=7.4, len=4.2, side="ul"),
              dict(xy=(980, 322, 78), label="ประตูวิหาร", t=8.8, len=2.8, side="ur")],
    cues=[("ได้เปลวไฟแล้ว ลงบ่อพญานาคเพื่อวาร์ปกลับลานกลาง", 0.4, 3.2),
          ("รอบลานกลางมีบททดสอบ 3 อย่าง จะเล่นอันไหนก่อนก็ได้", 3.8, 3.3),
          ("แต่ละอย่างให้เปลวไฟ 1 ดวง ครบ 3 ดวงระฆังทองจะเปิดประตูวิหาร", 7.4, 4.0)])
seg("s3_to_seer", "stage3", "stage3", ev("wp", "WP07", 0, 0.13), to=ev("camera", "SeerCamera", 0, -0.4), speed=2,
    keys=True)
seg("s3_seer", "stage3", "stage3", ev("camera", "SeerCamera", 0, -0.4), to=ev("wp", "WP13", 0, 0.0), keys=True,
    cues=[("ทางแห่งศรัทธา: ยืนบนแท่นโคม ทางล่องหนจะเรืองแสง และกล้องจะยกขึ้นให้เห็นทาง", 0.3, 5.0)])
seg("s3_path", "stage3", "stage3", ev("wp", "WP13", 0, 0.0), to=ev("fx", "FX_Collect", 1, 0.5), keys=True,
    cues=[("จำทางไว้ แล้วกลิ้งตรงไปหาสี่เหลี่ยมเรืองแสงที่จุดเลี้ยวทีละจุด", 0.2, 4.0),
          ("ลำดับคือ [A] [W] [A] [S] [A] อย่ากลิ้งลัด เพราะตรงกลางไม่มีพื้น", 4.6, 4.4),
          ("ถึงเกาะปลายทาง เก็บเปลวไฟดวงที่สองได้เลย", 9.6, 3.2)])
seg("s3_to_lanterns", "stage3", "stage3", ev("fx", "FX_Collect", 1, 0.5), to=ev("wp", "WP24", 0, 0.0), speed=2,
    keys=True)
seg("s3_mural", "stage3", "stage3", ev("wp", "WP24", 0, 0.0), hold=4.0, keys=False,
    callouts=[dict(target="MuralFrame", label="แดง  ทอง  น้ำเงิน", t=0.2, len=3.8)],
    cues=[("โคมสามสี: ภาพจิตรกรรมบอกลำดับ แดง → ทอง → น้ำเงิน", 0.2, 3.8)])
seg("s3_lanterns", "stage3", "stage3", ev("wp", "WP24", 0, 0.0), to=ev("fx", "FX_Collect", 2, 0.5), keys=True,
    callouts=[dict(target="LanternPlate_Red", label="1 แดง", t=0.7, len=1.2),
              dict(target="LanternPlate_Gold", label="2 ทอง", t=3.2, len=1.2),
              dict(target="LanternPlate_Blue", label="3 น้ำเงิน", t=5.0, len=1.2)],
    cues=[("กลิ้งทับแผ่นใต้โคมตามลำดับนั้น เปลวไฟดวงที่สามจะปรากฏกลางลาน", 0.2, 4.6)])
seg("s3_wrong", "stage3", "lanterns_wrong", ev("fx", "FX_Wrong", 0, -1.4), dur=3.6, keys=True, trans=("dissolve", 8),
    cues=[("ถ้ากดผิดลำดับ โคมจะดับหมด เริ่มใหม่ได้ทันที", 0.2, 3.3)])
seg("s3_doors", "stage3", "stage3", ev("wp", "WP32", 0, -0.2), to=ev("wp", "WP33", 0, 1.2), keys=True,
    trans=("dissolve", 8),
    callouts=[dict(target="GoldenBell", label="ระฆังตกลงแท่น", t=0.3, len=2.0),
              dict(target="TempleGate", label="ประตูวิหารเปิด", t=2.4, len=2.0)],
    boxes=[dict(ui=["GameUI/HUD/Slot1", "GameUI/HUD/Slot3"], label=None, t=0.3, len=1.8)],
    cues=[("ครบ 3 เปลว ระฆังทองตกลงแท่น ประตูวิหารก็เปิดออก", 0.3, 3.6)])
# the follow camera passes through the temple roof between WP34 and WP35, so that stretch is cut out
seg("s3_temple", "stage3", "stage3", ev("wp", "WP33", 0, 1.2), to=ev("wp", "WP34", 0, 0.25), keys=True)
seg("s3_summit", "stage3", "stage3", ev("wp", "WP35", 0, 1.55), to=ev("end", ""), keys=True, trans=("dissolve", 8),
    cues=[("กลิ้งผ่านวิหารขึ้นยอดปรางค์ แล้วแตะแท่นประทีปใหญ่เพื่อจุดไฟดวงสุดท้าย", 0.3, 4.6)])

# ================================================================================================= ending
seg("end_scene", "ending", "ending", at(0.4), dur=5.2, keys=False,
    cues=[("ประทีปลุกโชนอีกครั้ง ป่าหิมพานต์กลับมาสว่างไสว", 0.6, 3.6)])
seg("end_tips", "ending", "ending", at(5.6), dur=6.4, keys=False, blur=22,
    cards=[dict(card="tips", t=0.0, len=6.4)],
    cues=[("ติดตรงไหน กด [R] เริ่มด่านใหม่ หรือเลือกด่านจากเมนูหลักได้ทุกเมื่อ", 0.4, 4.6)])
seg("end_card", "ending", "ending", at(12.0), dur=4.0, hold=None, keys=False, blur=22,
    cards=[dict(card="end", t=0.0, len=5.4)],
    cues=[(END_LINE, 0.5, 3.2, False)])
seg("end_card_hold", "ending", "ending", at(15.95), hold=1.4, keys=False, blur=22)
