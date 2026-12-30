"""Interface languages. The code holds the English text; the tables below hold the rest.

tests/test_app.py fails when a text in the code has no translation here.
"""
APP, AUTHOR = "ScreenTune", "Golthan"
LANGUAGES = {"en": "English", "vi": "Tiếng Việt", "ja": "日本語", "zh": "简体中文"}
FONTS = {"ja": "Yu Gothic UI", "zh": "Microsoft YaHei UI"}  # Japanese and Chinese draw shared characters differently
current = "en"


def use(code):
    global current
    current = code if code in LANGUAGES else "en"


def tr(text):
    row = TEXTS.get(text)
    return row[COLUMNS[current]] if row and current in COLUMNS else text


COLUMNS = {"vi": 0, "ja": 1, "zh": 2}
TEXTS = {
    # tabs and headings
    "Color": ("Chỉnh màu", "色の調整", "颜色调整"),
    "Profiles": ("Profile", "プロファイル", "配置文件"),
    "Settings": ("Cài đặt", "設定", "设置"),
    "Pick a preset, or drag until it feels right": (
        "Chọn một mẫu, hoặc kéo tới khi thấy dễ chịu", "プリセットを選ぶか、心地よい色までスライダーを動かしてください",
        "选择预设，或拖动滑块直到看着舒服"),
    "Made by": ("Tác giả", "作者", "作者"),
    "Presets": ("Mẫu có sẵn", "プリセット", "预设"),
    "Use presets on all displays": ("Dùng mẫu cho mọi màn", "すべての画面に適用", "预设应用于所有显示器"),
    "Adjust each display": ("Chỉnh tay từng màn", "画面ごとの調整", "逐个显示器调整"),
    "Display being adjusted": ("Màn đang chỉnh", "調整する画面", "正在调整的显示器"),
    "Match colors": ("Đồng bộ màu", "色を同期", "同步颜色"),
    "Gives the other displays this one's brightness, color temperature, gamma, R/G/B, saturation and hue. "
    "Contrast stays, because every monitor has its own scale.": (
        "Các màn còn lại nhận độ sáng, nhiệt độ màu, gamma, R/G/B, độ bão hòa và sắc màu của màn đang chọn. "
        "Tương phản giữ riêng vì mỗi màn có thang khác nhau.",
        "選択中の画面の明るさ、色温度、ガンマ、RGB、彩度、色相を他の画面にも設定します。"
        "コントラストは機種ごとに目盛りが異なるため変更しません。",
        "将所选显示器的亮度、色温、伽马、RGB、饱和度和色相应用到其他显示器。对比度的刻度因显示器而异，因此保持不变。"),
    "Also removes what the photo found for this display.": (
        "Bỏ luôn kết quả cân bằng ảnh của màn này.", "この画面の写真による補正も消えます。", "同时清除此显示器的照片匹配结果。"),
    "Other displays follow this one": ("Các màn khác chỉnh theo màn này", "他の画面も連動させる", "其他显示器跟随此显示器"),
    "Every change goes to all displays, except contrast. What a photo found for each display stays.": (
        "Mọi thay đổi áp dụng cho tất cả các màn, trừ tương phản. Kết quả cân bằng ảnh của từng màn vẫn giữ nguyên.",
        "コントラスト以外の変更がすべての画面に反映されます。写真による各画面の補正は保たれます。",
        "除对比度外，所有更改都会应用到全部显示器。各显示器的照片匹配结果会保留。"),
    "Reset this display": ("Đặt lại màn này", "この画面をリセット", "重置此显示器"),
    # by feel, and colors inside the monitor
    "By feel": (
        "Theo cảm nhận",
        "感覚で調整",
        "按感觉调整"),
    "What is wrong with the picture?": (
        "Màn đang bị gì?",
        "画面の気になる点は？",
        "画面有什么问题？"),
    "Too dark": (
        "Tối quá",
        "暗すぎる",
        "太暗"),
    "Too bright, glaring": (
        "Chói quá",
        "まぶしすぎる",
        "太亮、刺眼"),
    "I cannot see dark areas": (
        "Không thấy rõ vùng tối",
        "暗い部分が見えない",
        "看不清暗处"),
    "Black looks gray": (
        "Màu đen bị xám",
        "黒が灰色に見える",
        "黑色发灰"),
    "Has a blue tint": (
        "Bị ám xanh dương",
        "青みがかっている",
        "偏蓝"),
    "Has a yellow tint": (
        "Bị ám vàng",
        "黄みがかっている",
        "偏黄"),
    "Has a green tint": (
        "Bị ám xanh lá",
        "緑がかっている",
        "偏绿"),
    "Has a pink tint": (
        "Bị ám hồng",
        "ピンクがかっている",
        "偏粉"),
    "Has a red tint": (
        "Bị ám đỏ",
        "赤みがかっている",
        "偏红"),
    "Colors look pale": (
        "Màu nhạt quá",
        "色が薄い",
        "颜色太淡"),
    "Colors look too strong": (
        "Màu gắt quá",
        "色が濃すぎる",
        "颜色太浓"),
    "How would you like it?": (
        "Bạn muốn màn thế nào?",
        "どんな画面にしたいですか？",
        "想要什么效果？"),
    "A bit brighter": (
        "Sáng hơn một chút",
        "少し明るく",
        "稍亮一点"),
    "A bit darker": (
        "Tối hơn một chút",
        "少し暗く",
        "稍暗一点"),
    "A bit warmer (yellow)": (
        "Ấm hơn (hơi vàng)",
        "少し暖かく（黄色寄り）",
        "稍暖（偏黄）"),
    "A bit cooler (blue)": (
        "Mát hơn (hơi xanh)",
        "少し涼しく（青寄り）",
        "稍冷（偏蓝）"),
    "More vivid colors": (
        "Màu tươi hơn",
        "色を鮮やかに",
        "颜色更鲜艳"),
    "Calmer colors": (
        "Màu dịu hơn",
        "色を落ち着かせる",
        "颜色更柔和"),
    "Easier on the eyes": (
        "Dịu mắt hơn",
        "目にやさしく",
        "更护眼"),
    "What the app did": (
        "App đã làm gì",
        "行った調整",
        "已做的调整"),
    "Change": (
        "Chỉnh",
        "対象",
        "调整"),
    "All displays": (
        "Tất cả các màn",
        "すべての画面",
        "所有显示器"),
    "Click what you see or what you want. Each click is a small step. If you went too far, click the opposite: the steps get smaller until it fits.": (
        "Bấm vào điều bạn thấy hoặc điều bạn muốn. Mỗi lần bấm là một nấc nhỏ. Nếu lỡ quá tay, bấm nút ngược lại: các nấc sẽ nhỏ dần cho đến khi vừa ý.",
        "見えている症状か希望を選んでください。1 回押すごとに少しずつ変わります。行き過ぎたら反対のボタンを押すと、変化が小さくなりちょうどよい所に近づきます。",
        "点击您看到的问题或想要的效果，每次只调一小步。如果调过头，请点相反的按钮，步幅会逐渐变小，直到合适。"),
    "The light behind the picture changes, so the colors stay the same.": (
        "Chỉ đổi độ sáng của đèn nền nên màu vẫn giữ nguyên.",
        "バックライトの明るさだけが変わるので、色はそのままです。",
        "只改变背光亮度，颜色保持不变。"),
    "The brightness cannot go further, so the middle tones move instead. Black and white stay.": (
        "Độ sáng đã hết mức nên app chỉnh các tông giữa. Đen và trắng giữ nguyên.",
        "明るさはこれ以上変えられないため、中間の階調を調整しました。黒と白はそのままです。",
        "亮度已到极限，因此改为调整中间调。黑与白保持不变。"),
    "Going further would spoil the picture. Change the light in the room instead.": (
        "Chỉnh thêm sẽ làm hỏng hình. Hãy đổi ánh sáng trong phòng.",
        "これ以上は画質が崩れます。部屋の明るさを変えてみてください。",
        "再调会损害画面，请改为调整室内光线。"),
    "Dark areas get lighter, so details show.": (
        "Vùng tối sáng lên để thấy rõ chi tiết.",
        "暗い部分が明るくなり、細部が見えます。",
        "暗处变亮，细节更清楚。"),
    "Dark areas get deeper, so the picture looks less washed out.": (
        "Vùng tối sâu hơn nên hình bớt bạc.",
        "暗い部分が締まり、白っぽさが減ります。",
        "暗处更深，画面不再发白。"),
    "A tint this strong needs a photo. Use the Photo tab.": (
        "Ám màu nặng thế này nên cân bằng ảnh. Hãy dùng tab Ảnh chụp.",
        "ここまで強い色かぶりは写真での補正が必要です。「写真」タブをお使いください。",
        "偏色这么严重需要用照片校正，请使用“照片”页。"),
    "White and gray move toward neutral.": (
        "Màu trắng và xám được kéo về trung tính.",
        "白とグレーを無彩色に近づけました。",
        "白色和灰色向中性靠拢。"),
    "Gray stays gray; only the colors change.": (
        "Màu xám giữ nguyên, chỉ các màu khác thay đổi.",
        "グレーはそのままで、色だけが変わります。",
        "灰色不变，只改变彩色。"),
    "Going further would make skin look unnatural.": (
        "Chỉnh thêm thì màu da sẽ mất tự nhiên.",
        "これ以上は肌の色が不自然になります。",
        "再调会让肤色不自然。"),
    "Less blue light and a softer screen.": (
        "Bớt ánh sáng xanh và màn dịu hơn.",
        "青い光を減らし、画面をやわらかくしました。",
        "减少蓝光，画面更柔和。"),
    "White moves along the natural line from candle light to blue sky.": (
        "Màu trắng đổi theo dải ánh sáng tự nhiên, từ ánh nến đến trời xanh.",
        "白を、ろうそくの光から青空までの自然な光の色に沿って動かしました。",
        "白色沿着从烛光到蓝天的自然光色变化。"),
    "This is as far as it still looks good.": (
        "Đây là mức xa nhất mà hình vẫn đẹp.",
        "きれいに見えるのはここまでです。",
        "再调就不好看了。"),
    "This display cannot change that.": (
        "Màn này không chỉnh được mục đó.",
        "この画面では変更できません。",
        "此显示器无法调整该项。"),
    "Changed inside the monitor: {names}.": (
        "Chỉnh trong màn: {names}.",
        "モニター内で調整: {names}。",
        "在显示器内调整：{names}。"),
    "Changed through Windows: {names}.": (
        "Chỉnh qua Windows: {names}.",
        "Windows で調整: {names}。",
        "通过 Windows 调整：{names}。"),
    "Change colors inside the monitor when it allows that": (
        "Chỉnh màu thẳng trong màn nếu màn cho phép",
        "可能な場合はモニター内で色を調整する",
        "显示器支持时在其内部调整颜色"),
    "Otherwise, colors change through Windows. Turn this off if your monitor reacts strangely.": (
        "Nếu không, màu được chỉnh qua Windows. Hãy tắt mục này nếu màn phản ứng lạ.",
        "オフの場合は Windows で色を調整します。モニターの動作がおかしいときはオフにしてください。",
        "否则通过 Windows 调整颜色。如果显示器反应异常，请关闭此项。"),
    "Check the monitors": (
        "Kiểm tra màn hình",
        "モニターを確認",
        "检查显示器"),
    "Asking the monitors…": (
        "Đang hỏi các màn…",
        "モニターに問い合わせています…",
        "正在询问显示器…"),
    "Can be changed inside the monitor: {names}.": (
        "Chỉnh được trong màn: {names}.",
        "モニター内で調整できる項目: {names}。",
        "可在显示器内调整：{names}。"),
    "Not offered to the PC: {names}.": (
        "Màn không cho máy tính chỉnh: {names}.",
        "PC から変更できない項目: {names}。",
        "不允许电脑调整：{names}。"),
    "This display cannot be controlled from the PC. If its own menu has an option called DDC/CI, turn it on and check again.": (
        "Màn này không cho điều khiển từ máy tính. Nếu menu của màn có mục DDC/CI, hãy bật lên rồi kiểm tra lại.",
        "この画面は PC から操作できません。モニターのメニューに DDC/CI があればオンにして、もう一度確認してください。",
        "无法从电脑控制此显示器。如果显示器菜单中有 DDC/CI 选项，请开启后重新检查。"),
    "This only reads; nothing was changed. To get help, copy the result and send it.": (
        "App chỉ đọc, không thay đổi gì. Cần hỗ trợ thì sao chép kết quả rồi gửi đi.",
        "読み取りだけで、何も変更していません。相談するときは結果をコピーして送ってください。",
        "仅读取信息，未做任何更改。如需帮助，请复制结果并发送。"),
    "Copy the result": (
        "Sao chép kết quả",
        "結果をコピー",
        "复制结果"),
    "the monitor did not answer": (
        "màn không trả lời",
        "モニターが応答しませんでした",
        "显示器没有响应"),
    "a setting inside the monitor is not back yet": (
        "chưa trả được một thiết lập trong màn",
        "モニター内の設定を元に戻せませんでした",
        "显示器内的某项设置未能恢复"),
    # photo
    "Photo": ("Ảnh chụp", "写真", "照片"),
    "Take the photo": ("Chụp ảnh", "写真を撮る", "拍照"),
    "Turn off HDR and Night Light. The displays should have been on for 30 minutes.": (
        "Tắt HDR và Night Light. Các màn nên bật sẵn được 30 phút.",
        "HDR と夜間モードをオフにします。画面は点灯してから 30 分ほど待ちます。", "关闭 HDR 和夜间模式。显示器应已开启 30 分钟。"),
    "Darken the room and wipe the lens. No flash and no filter.": (
        "Làm tối phòng và lau ống kính. Không dùng đèn flash, không dùng bộ lọc.",
        "部屋を暗くし、レンズを拭きます。フラッシュとフィルターは使いません。", "让房间变暗并擦拭镜头。不要使用闪光灯和滤镜。"),
    "Click the button below. Every display then shows a color chart.": (
        "Bấm nút bên dưới. Mỗi màn sẽ hiện một bảng màu.",
        "下のボタンを押すと、すべての画面にカラーチャートが表示されます。", "点击下面的按钮，每台显示器都会显示一张色卡。"),
    "From your usual seat, take one photo of all displays, with every corner in it.": (
        "Từ chỗ ngồi hằng ngày, chụp tất cả các màn trong một ảnh, thấy đủ mọi góc màn.",
        "いつもの席から、すべての画面を四隅まで入れて 1 枚に撮ります。", "在平时的座位上，用一张照片拍下所有显示器，并拍到每个角。"),
    "Tap and hold on a white square, then lower the exposure a little, so that white looks light gray.": (
        "Chạm giữ vào một ô trắng, rồi giảm sáng một chút để ô trắng trông hơi xám.",
        "白いマスを長押しし、白が薄い灰色に見えるまで露出を少し下げます。", "长按一个白色方块，然后略微降低曝光，让白色看起来像浅灰色。"),
    "Click or press Esc to close the charts. Send the original photo to this computer by cable or as a file. Chat apps "
    "shrink pictures.": (
        "Bấm chuột hoặc phím Esc để đóng bảng màu. Gửi ảnh gốc vào máy này qua cáp hoặc gửi dạng tệp. "
        "App chat thường nén ảnh.",
        "クリックか Esc キーでチャートを閉じます。元の写真をケーブルか「ファイル」としてこのパソコンに送ります。"
        "チャットアプリは画像を圧縮します。",
        "点击或按 Esc 关闭色卡。用数据线或以“文件”形式把原图传到这台电脑。聊天软件会压缩图片。"),
    "Show the color charts": ("Hiện bảng màu", "カラーチャートを表示", "显示色卡"),
    "Check the photo": ("Kiểm tra ảnh", "写真の確認", "检查照片"),
    "Drop the photo here": ("Kéo thả ảnh vào đây", "ここに写真をドロップ", "将照片拖放到这里"),
    "Choose a photo…": ("Chọn ảnh…", "写真を選択…", "选择照片…"),
    "Paste": ("Dán", "貼り付け", "粘贴"),
    "Checking the photo…": ("Đang kiểm tra ảnh…", "写真を確認しています…", "正在检查照片…"),
    "The photo is good.": ("Ảnh đạt.", "写真は良好です。", "照片合格。"),
    "The photo is good, but matching needs at least two displays.": (
        "Ảnh đạt, nhưng cần ít nhất hai màn mới cân màu được.", "写真は良好ですが、色を合わせるには画面が 2 台以上必要です。",
        "照片合格，但至少需要两台显示器才能匹配颜色。"),
    "{name}: color difference {d}, {b}% as bright as {goal}.": (
        "{name}: lệch màu {d}, độ sáng bằng {b}% của {goal}.", "{name}: 色の差 {d}、明るさは {goal} の {b}%。",
        "{name}：色差 {d}，亮度为 {goal} 的 {b}%。"),
    "Make the others look like": ("Cho các màn khác giống", "他の画面を合わせる先", "让其他显示器接近"),
    "Colors matched. Presets and sliders keep the match. If it looks wrong, click Undo. "
    "For a finer match, show the charts again and take a new photo.": (
        "Đã cân màu. Đổi mẫu hay kéo thanh trượt vẫn giữ kết quả này. Nếu thấy không ổn, bấm Hoàn tác. Muốn khớp hơn, hãy hiện lại bảng màu và chụp ảnh mới.",
        "色を合わせました。プリセットやスライダーを変えても保たれます。違和感があれば「元に戻す」を押してください。さらに合わせるには、もう一度チャートを表示して撮り直します。",
        "颜色已匹配。更换预设或拖动滑块时会保留。如果看着不对，请点击“撤销”。想更接近，请再次显示色卡并重新拍照。"),
    "The photo could not be opened: {reason}.": (
        "Không mở được ảnh: {reason}.", "写真を開けませんでした: {reason}。", "无法打开照片：{reason}。"),
    "there is no photo to paste": ("không có ảnh nào để dán", "貼り付ける写真がありません", "没有可粘贴的照片"),
    "the displays have changed, try again in a few seconds": (
        "các màn vừa thay đổi, hãy thử lại sau vài giây", "画面の構成が変わりました。数秒後にもう一度お試しください",
        "显示器有变化，请几秒后重试"),
    "The displays have changed since this photo. Show the charts again and take a new one.": (
        "Các màn đã thay đổi từ lúc chụp ảnh này. Hãy hiện lại bảng màu và chụp ảnh mới.",
        "この写真を撮った後に画面の構成が変わりました。もう一度チャートを表示して撮り直してください。",
        "拍照后显示器有变化。请再次显示色卡并重新拍照。"),
    "the photo is larger than 80 MB": ("ảnh lớn hơn 80 MB", "写真が 80 MB を超えています", "照片大于 80 MB"),
    "this file is not a photo the app can read. Use JPG, PNG or HEIC": (
        "app không đọc được file này. Hãy dùng ảnh JPG, PNG hoặc HEIC",
        "この写真は読み込めません。JPG、PNG、HEIC を使ってください", "无法读取此文件。请使用 JPG、PNG 或 HEIC"),
    "{name}: only {n} of the 4 corner marks are visible. Keep the whole display in the photo and in focus, "
    "with no corner behind another display.": (
        "{name}: chỉ thấy {n} trên 4 mã ở góc. Hãy chụp trọn màn, lấy nét rõ và đừng để màn khác che mất góc.",
        "{name}: 四隅のマークのうち {n} 個しか見えません。画面全体を入れてピントを合わせ、角が他の画面に隠れないようにしてください。",
        "{name}：4 个角标只看到 {n} 个。请拍下整个显示器并对好焦，不要让其他显示器挡住边角。"),
    "{name}: too small in the photo. Move closer or use the full photo size.": (
        "{name}: quá nhỏ trong ảnh. Hãy lại gần hơn hoặc chụp ở độ phân giải đầy đủ.",
        "{name}: 写真の中で小さすぎます。近づくか、最大サイズで撮ってください。", "{name}：在照片中太小。请靠近一些，或使用最大照片尺寸。"),
    "{name}: this is a screenshot. Take a photo with a phone or camera.": (
        "{name}: đây là ảnh chụp màn hình. Hãy chụp bằng điện thoại hoặc máy ảnh.",
        "{name}: これはスクリーンショットです。スマホかカメラで撮ってください。", "{name}：这是截屏。请用手机或相机拍照。"),
    "{name}: too bright. Lower the exposure until white is no longer blown out.": (
        "{name}: quá sáng. Giảm sáng tới khi ô trắng không còn bị cháy.",
        "{name}: 明るすぎます。白が飛ばなくなるまで露出を下げてください。", "{name}：太亮。请降低曝光，直到白色不再过曝。"),
    "{name}: too dark. Raise the exposure a little.": (
        "{name}: quá tối. Tăng sáng lên một chút.", "{name}: 暗すぎます。露出を少し上げてください。", "{name}：太暗。请稍微提高曝光。"),
    "{name}: blurred. Hold the phone still or rest it on something.": (
        "{name}: bị mờ. Hãy giữ chắc máy hoặc kê máy lên vật gì đó.",
        "{name}: ぼやけています。スマホをしっかり持つか、何かに固定してください。", "{name}：模糊。请拿稳手机或将其靠在物体上。"),
    "{name}: light falls on the display. Darken the room, and turn lamps and windows away from it.": (
        "{name}: có ánh sáng hắt vào màn. Hãy làm tối phòng, tránh đèn và cửa sổ chiếu vào màn.",
        "{name}: 画面に光が当たっています。部屋を暗くし、照明や窓の光が当たらないようにしてください。",
        "{name}：有光照到显示器。请让房间变暗，避免灯光和窗户照到它。"),
    "{name}: one side is much darker than the other. Stand more in front, or tilt the display towards you.": (
        "{name}: một phía tối hơn hẳn phía kia. Hãy đứng chính diện hơn, hoặc ngả màn về phía bạn.",
        "{name}: 片側がもう片側よりかなり暗く写っています。もっと正面から撮るか、画面を自分の方へ傾けてください。",
        "{name}：一侧明显比另一侧暗。请更正对显示器拍摄，或将显示器朝您倾斜。"),
    "{name}: stripes in the photo. Change the distance or the angle a little.": (
        "{name}: ảnh có vân sọc. Hãy đổi khoảng cách hoặc góc chụp một chút.",
        "{name}: 写真に縞模様があります。距離か角度を少し変えてください。", "{name}：照片中有条纹。请稍微改变距离或角度。"),
    # settings of a display
    "Brightness": ("Độ sáng", "明るさ", "亮度"),
    "Contrast": ("Tương phản", "コントラスト", "对比度"),
    "Gamma": ("Gamma", "ガンマ", "伽马"),
    "Color temperature": ("Nhiệt độ màu", "色温度", "色温"),
    "Red": ("Đỏ", "赤", "红"),
    "Green": ("Lục", "緑", "绿"),
    "Blue": ("Lam", "青", "蓝"),
    "Saturation": ("Độ bão hòa", "彩度", "饱和度"),
    "Hue": ("Sắc màu", "色相", "色相"),
    "original colors": ("màu gốc", "元の色", "原始颜色"),
    "HDR is on. Turn HDR off to adjust this": (
        "Đang bật HDR, hãy tắt HDR để chỉnh", "HDR がオンです。調整するにはオフにしてください", "HDR 已开启，请先关闭 HDR 再调整"),
    "This monitor cannot be adjusted from the computer": (
        "Màn này không cho chỉnh từ máy tính", "この画面はパソコンから調整できません", "此显示器不支持从电脑调整"),
    "The graphics card does not support this here": (
        "Card đồ họa của màn này không hỗ trợ", "この画面ではグラフィックカードが対応していません", "此显示器所用的显卡不支持"),
    "This display does not support color curves": (
        "Màn này không hỗ trợ bảng gamma", "この画面はガンマ調整に対応していません", "此显示器不支持伽马调整"),
    # presets
    "Neutral": ("Trung tính", "標準", "标准"),
    "The monitor's own colors: 6500K, gamma 2.2. For web, photos and design.": (
        "Màu gốc của màn: 6500K, gamma 2.2. Hợp với web, ảnh và thiết kế.",
        "画面本来の色（6500K、ガンマ 2.2）。ウェブ、写真、デザイン向け。", "显示器原始颜色：6500K，伽马 2.2。适合网页、照片和设计。"),
    "Daytime": ("Ban ngày", "昼間", "白天"),
    "Bright room: 6500K, gamma 2.0 so dark areas stay visible.": (
        "Phòng sáng: 6500K, gamma 2.0 để vùng tối vẫn dễ nhìn.",
        "明るい部屋向け。6500K、ガンマ 2.0 で暗部も見やすく。", "明亮房间：6500K，伽马 2.0，暗部依然清晰。"),
    "Easy eyes": ("Dịu mắt", "目にやさしい", "柔和"),
    "Long hours of work: 5500K, slightly warm.": (
        "Làm việc nhiều giờ: 5500K, hơi ấm.",
        "長時間の作業向け。5500K の少し暖かい色。", "长时间工作：5500K，略微偏暖。"),
    "Evening": ("Buổi tối", "夕方", "傍晚"),
    "After sunset: 4200K, warm.": (
        "Sau khi mặt trời lặn: 4200K, ấm.",
        "日没後向け。4200K の暖かい色。", "日落之后：4200K，温暖。"),
    "Late night": ("Đêm khuya", "深夜", "深夜"),
    "Dark room: 3400K like a halogen lamp, very warm.": (
        "Phòng tối: 3400K như đèn halogen, rất ấm.", "暗い部屋向け。ハロゲン灯のような 3400K のとても暖かい色。",
        "昏暗房间：3400K，如卤素灯般非常温暖。"),
    "Reading": ("Đọc sách", "読書", "阅读"),
    "Like paper: 5000K, paler colors.": (
        "Giống giấy: 5000K, màu nhạt bớt.", "紙のような 5000K、色は控えめ。", "如同纸张：5000K，颜色更淡。"),
    "Movies": ("Xem phim", "映画", "电影"),
    "Dark room: 6500K, gamma 2.4 for deeper shadows.": (
        "Phòng tối: 6500K, gamma 2.4 cho vùng tối sâu hơn.", "暗い部屋向け。6500K、ガンマ 2.4 で影を深く。",
        "昏暗房间：6500K，伽马 2.4，暗部更深。"),
    "Gaming": ("Chơi game", "ゲーム", "游戏"),
    "Richer colors and lifted shadows, so opponents are easier to see.": (
        "Màu đậm hơn, vùng tối sáng lên để dễ thấy đối thủ.", "色を鮮やかに、暗部を明るくして敵を見つけやすく。",
        "颜色更鲜艳，暗部更亮，更容易发现对手。"),
    "Print": ("In ấn", "印刷", "印刷"),
    "Compare with prints: D50 white (5000K), gamma 2.2.": (
        "So màu với bản in: trắng D50 (5000K), gamma 2.2.", "印刷物との比較向け。白色点 D50（5000K）、ガンマ 2.2。",
        "与印刷品对比：D50 白点（5000K），伽马 2.2。"),
    "Grayscale": ("Đen trắng", "モノクロ", "黑白"),
    "No color, for focus and less pull from social media.": (
        "Bỏ màu để tập trung, bớt bị cuốn vào mạng xã hội.", "色をなくして集中しやすく、SNS の誘惑も減らします。",
        "去除颜色，帮助专注，减少社交媒体的吸引。"),
    # test strip
    "Color test strip": ("Dải thử màu", "カラーテスト", "颜色测试条"),
    "Greys, sample colors, near-black and near-white patches to judge by eye while adjusting": (
        "Các ô xám, ô màu mẫu, ô gần đen và ô gần trắng để soi bằng mắt khi chỉnh",
        "調整しながら目で確認するためのグレー、見本色、黒に近い色、白に近い色", "调整时供目视判断的灰阶、样本色、近黑和近白色块"),
    "Dark: see all 5": ("Tối: thấy đủ 5 ô", "暗部：5 つ見えるか", "暗部：可见 5 格"),
    "Light: see all 5": ("Sáng: thấy đủ 5 ô", "明部：5 つ見えるか", "亮部：可见 5 格"),
    # profiles
    "Saved profiles": ("Profile đã lưu", "保存したプロファイル", "已保存的配置文件"),
    "A profile remembers the colors of every display. Double-click to use one.": (
        "Mỗi profile nhớ màu của tất cả các màn. Bấm đúp để dùng.",
        "プロファイルはすべての画面の色を記憶します。ダブルクリックで適用します。", "配置文件会记住所有显示器的颜色。双击即可使用。"),
    "Actions": ("Thao tác", "操作", "操作"),
    "Icons": ("Ô vuông", "アイコン", "图标"),
    "List": ("Danh sách", "リスト", "列表"),
    "Profile list": ("Danh sách profile", "プロファイル一覧", "配置文件列表"),
    "Save current colors…": ("Lưu màu hiện tại…", "現在の色を保存…", "保存当前颜色…"),
    "Use": ("Dùng", "適用", "使用"),
    "Update with current colors": ("Cập nhật theo màu hiện tại", "現在の色で更新", "用当前颜色更新"),
    "Rename…": ("Đổi tên…", "名前を変更…", "重命名…"),
    "Delete": ("Xóa", "削除", "删除"),
    "Copy code": ("Sao chép mã", "コードをコピー", "复制代码"),
    "Paste code…": ("Dán mã…", "コードを貼り付け…", "粘贴代码…"),
    "Paste code": ("Dán mã", "コードを貼り付け", "粘贴代码"),
    "Continue": ("Tiếp tục", "続ける", "继续"),
    "Code copied: {code}": ("Đã sao chép mã: {code}", "コードをコピーしました：{code}", "已复制代码：{code}"),
    "The colors are saved as a new profile. Code:": (
        "Màu trong mã sẽ được lưu thành profile mới. Mã:", "色は新しいプロファイルとして保存されます。コード：",
        "颜色将保存为新的配置文件。代码："),
    "a code can hold 8 displays at most": (
        "một mã chỉ chứa được tối đa 8 màn", "1 つのコードに保存できる画面は 8 台までです", "一个代码最多包含 8 台显示器"),
    "this is not a ScreenTune code": (
        "đây không phải mã của ScreenTune", "ScreenTune のコードではありません", "这不是 ScreenTune 代码"),
    "the code has a typing mistake or a part is missing": (
        "mã bị gõ sai hoặc thiếu một phần", "コードに誤りがあるか、一部が欠けています", "代码有误或不完整"),
    "Save new profile": ("Lưu profile mới", "新しいプロファイルを保存", "保存新配置文件"),
    "Rename profile": ("Đổi tên profile", "プロファイル名を変更", "重命名配置文件"),
    "Profile name:": ("Tên profile:", "プロファイル名：", "配置文件名称："),
    "A profile named “{name}” exists. Replace it?": (
        "Đã có profile “{name}”. Ghi đè?", "「{name}」は既にあります。置き換えますか？", "已有配置文件“{name}”。要替换吗？"),
    "Replace “{name}” with the current colors?": (
        "Ghi màu hiện tại đè lên “{name}”?", "「{name}」を現在の色で上書きしますか？", "用当前颜色替换“{name}”吗？"),
    "Delete the profile “{name}” for good?": (
        "Xóa hẳn profile “{name}”?", "プロファイル「{name}」を完全に削除しますか？", "要永久删除配置文件“{name}”吗？"),
    "That did not work: {reason}.": ("Không thực hiện được: {reason}.", "実行できませんでした：{reason}。", "操作失败：{reason}。"),
    "The file could not be written: {reason}.": (
        "Không ghi được file: {reason}.", "ファイルに書き込めませんでした：{reason}。", "无法写入文件：{reason}。"),
    "this profile has nothing for the connected displays": (
        "profile này không có thông số cho màn đang cắm", "接続中の画面の設定がこのプロファイルにありません",
        "此配置文件没有适用于已连接显示器的设置"),
    "the color settings are missing": ("thiếu phần thông số màu", "色の設定がありません", "缺少颜色设置"),
    "the value for “{name}” is not valid": (
        "giá trị “{name}” không hợp lệ", "「{name}」の値が正しくありません", "“{name}”的值无效"),
    "the list of displays is missing": ("thiếu danh sách màn", "画面の一覧がありません", "缺少显示器列表"),
    "the display information is not valid": (
        "thông tin màn không hợp lệ", "画面の情報が正しくありません", "显示器信息无效"),
    "this is not a profile of this app": (
        "không phải profile của ứng dụng này", "このアプリのプロファイルではありません", "这不是本应用的配置文件"),
    "the profile name is not valid": ("tên profile không hợp lệ", "プロファイル名が正しくありません", "配置文件名称无效"),
    "the file is too large": ("file quá lớn", "ファイルが大きすぎます", "文件过大"),
    "the file could not be read": ("không đọc được file", "ファイルを読み込めませんでした", "无法读取文件"),
    "the file content is not valid": ("nội dung file không hợp lệ", "ファイルの内容が正しくありません", "文件内容无效"),
    # settings tab
    "Language": ("Ngôn ngữ", "言語", "语言"),
    "Shortcuts": ("Lối tắt", "ショートカット", "快捷方式"),
    "Desktop": ("Màn hình nền", "デスクトップ", "桌面"),
    "Start menu": ("Menu Start", "スタートメニュー", "开始菜单"),
    "Displays": ("Màn hình", "ディスプレイ", "显示器"),
    "Edit details…": ("Sửa thông tin…", "情報を編集…", "编辑信息…"),
    "Saving and restoring": ("Lưu và khôi phục", "保存と復元", "保存与还原"),
    "Every change is saved at once. The colors stay after you close the app or restart the computer.": (
        "Mỗi lần chỉnh đều được lưu ngay. Tắt app hay khởi động lại máy thì màu vẫn giữ nguyên.",
        "変更はすぐに保存されます。アプリを閉じても、パソコンを再起動しても色はそのままです。",
        "每次更改都会立即保存。关闭应用或重启电脑后颜色保持不变。"),
    "Brightness or contrast below 10% must be confirmed within 15 seconds, so a dark screen cannot trap you.": (
        "Độ sáng hoặc tương phản dưới 10% cần bạn xác nhận trong 15 giây, để không bị kẹt ở màn quá tối.",
        "明るさやコントラストを 10% 未満にしたときは、画面が見えなくなるのを防ぐため 15 秒以内に確認が必要です。",
        "亮度或对比度低于 10% 时需在 15 秒内确认，以免屏幕过暗而无法操作。"),
    "While the app is open, Ctrl+Alt+Shift+R brings back the original colors if you cannot see clearly. "
    "When it is closed, run restore.bat in the app's folder.": (
        "Khi app đang mở, nhấn Ctrl+Alt+Shift+R để về màu gốc nếu không nhìn rõ. "
        "Khi app đã tắt, chạy restore.bat trong thư mục của app.",
        "画面が見づらいときは、アプリを開いた状態で Ctrl+Alt+Shift+R を押すと元の色に戻ります。"
        "閉じているときは、アプリのフォルダーにある restore.bat を実行してください。",
        "看不清时，在应用打开的情况下按 Ctrl+Alt+Shift+R 可恢复原始颜色。应用关闭时，请运行应用文件夹中的 restore.bat。"),
    "Another app is using Ctrl+Alt+Shift+R. Use the Restore button or run restore.bat instead.": (
        "Phím tắt Ctrl+Alt+Shift+R đang bị ứng dụng khác dùng. Hãy dùng nút Khôi phục màu gốc hoặc chạy restore.bat.",
        "Ctrl+Alt+Shift+R は他のアプリが使用中です。復元ボタンか restore.bat を使ってください。",
        "Ctrl+Alt+Shift+R 已被其他应用占用。请使用还原按钮或运行 restore.bat。"),
    "About": ("Giới thiệu", "このアプリについて", "关于"),
    "{app}, version 1. Made by {author}.": (
        "{app}, bản 1. Tác giả: {author}.", "{app} バージョン 1。作者：{author}。", "{app}，版本 1。作者：{author}。"),
    # display details
    "Display details (optional)": ("Thông tin màn (không bắt buộc)", "画面の情報（任意）", "显示器信息（可选）"),
    "Identifier": ("Mã nhận dạng", "識別子", "标识符"),
    "Maker, year": ("Hãng, năm sản xuất", "メーカー、製造年", "厂商、生产年份"),
    "Display name": ("Tên hiển thị", "表示名", "显示名称"),
    "Panel (IPS, VA, OLED…)": ("Tấm nền (IPS, VA, OLED…)", "パネル（IPS、VA、OLED…）", "面板（IPS、VA、OLED…）"),
    "Size (inches)": ("Kích thước (inch)", "サイズ（インチ）", "尺寸（英寸）"),
    "Peak brightness (nits)": ("Độ sáng tối đa (nits)", "最大輝度（nit）", "最大亮度（尼特）"),
    "Color gamut (such as 99% sRGB)": ("Dải màu (ví dụ 99% sRGB)", "色域（例：sRGB 99%）", "色域（如 99% sRGB）"),
    "Color temperature (K)": ("Nhiệt độ màu (K)", "色温度（K）", "色温（K）"),
    "Laptop panel": ("Màn laptop", "ノートPCの画面", "笔记本屏幕"),
    "Other port": ("Cổng khác", "その他の端子", "其他接口"),
    # footer and messages
    "Looking for displays…": ("Đang tìm màn hình…", "画面を探しています…", "正在查找显示器…"),
    "Keep this level": ("Giữ mức này", "この設定を保つ", "保留此设置"),
    "Undo": ("Hoàn tác", "元に戻す", "撤销"),
    "Restore original colors": ("Khôi phục màu gốc", "元の色に戻す", "恢复原始颜色"),
    "Goes back in {seconds} seconds": (
        "Tự hoàn tác sau {seconds} giây", "{seconds} 秒後に元に戻ります", "{seconds} 秒后自动撤销"),
    "Note: {text}": ("Lưu ý: {text}", "注意：{text}", "注意：{text}"),
    "Saved. The colors stay after you close the app or restart the computer.": (
        "Đã lưu. Màu được giữ cả khi tắt app và khởi động lại máy.",
        "保存しました。アプリを閉じても再起動しても色はそのままです。", "已保存。关闭应用或重启电脑后颜色保持不变。"),
    "This is very dark. Can you still see well?": (
        "Mức này rất tối. Bạn vẫn nhìn rõ chứ?", "とても暗い設定です。見えていますか？", "当前非常暗。您还能看清吗？"),
    "The displays show their original colors.": (
        "Đang dùng màu gốc của màn.", "元の色で表示しています。", "正在使用显示器的原始颜色。"),
    "Not confirmed, so the earlier colors are back.": (
        "Không có xác nhận nên đã quay lại màu trước đó.", "確認がなかったため、前の色に戻しました。", "未确认，已恢复之前的颜色。"),
    "The settings could not be saved: {reason}": (
        "Không lưu được thiết lập: {reason}", "設定を保存できませんでした：{reason}", "无法保存设置：{reason}"),
    "Error while changing colors: {reason}": (
        "Lỗi khi chỉnh màu: {reason}", "色の変更中にエラーが発生しました：{reason}", "更改颜色时出错：{reason}"),
    "The backup of the original colors is damaged. Restoring will use the Windows standard curve; "
    "brightness and contrast may need the monitor's own buttons.": (
        "File sao lưu màu gốc bị hỏng. Khôi phục sẽ dùng bảng màu chuẩn của Windows; "
        "độ sáng và tương phản có thể phải chỉnh lại trên thân màn.",
        "元の色のバックアップが壊れています。復元には Windows の標準カーブを使います。"
        "明るさとコントラストは画面本体のボタンで調整が必要な場合があります。",
        "原始颜色的备份已损坏。还原时将使用 Windows 标准曲线；亮度和对比度可能需要用显示器按键调整。"),
    "Another program (Night Light, f.lux, a game…) keeps changing the colors. "
    "Turn it off and adjust again; this app has stopped reapplying for now.": (
        "Phần mềm khác (Night Light, f.lux, game…) liên tục đổi màu. "
        "Hãy tắt nó rồi chỉnh lại; ứng dụng tạm ngừng áp dụng lại.",
        "他のプログラム（夜間モード、f.lux、ゲームなど）が色を変え続けています。"
        "それをオフにしてから調整し直してください。再適用は一時停止しています。",
        "其他程序（夜间模式、f.lux、游戏等）不断更改颜色。请将其关闭后重新调整；本应用已暂停重新应用。"),
    "{display}: {problem}": ("{display}: {problem}", "{display}：{problem}", "{display}：{problem}"),
    "Windows did not accept the color profile": (
        "Windows không nhận profile màu", "Windows がカラープロファイルを受け付けませんでした", "Windows 未接受颜色配置文件"),
    "Windows refused this color, choose a milder one": (
        "Windows từ chối mức màu này, hãy chọn mức nhẹ hơn", "Windows がこの色を拒否しました。控えめな値にしてください",
        "Windows 拒绝了此颜色，请选择更温和的设置"),
    "the monitor ignored the brightness command": (
        "màn không nhận lệnh độ sáng", "明るさの指示に画面が応答しませんでした", "显示器未响应亮度命令"),
    "the monitor ignored the contrast command": (
        "màn không nhận lệnh tương phản", "コントラストの指示に画面が応答しませんでした", "显示器未响应对比度命令"),
    "the color profile is still installed": (
        "chưa gỡ được profile màu", "カラープロファイルを削除できませんでした", "颜色配置文件未能移除"),
    "the color curve is not back yet": (
        "chưa trả được bảng gamma", "ガンマを元に戻せませんでした", "伽马曲线未能恢复"),
    "The backup of the original colors could not be read: {reason}. Try again later; nothing was changed.": (
        "Không đọc được bản sao lưu màu gốc: {reason}. Hãy thử mở lại sau; ứng dụng chưa thay đổi gì.",
        "元の色のバックアップを読み込めませんでした：{reason}。後でもう一度お試しください。何も変更していません。",
        "无法读取原始颜色的备份：{reason}。请稍后重试；未做任何更改。"),
    "Done.": ("Xong.", "完了しました。", "完成。"),
    "Yes": ("Có", "はい", "是"),
    "No": ("Không", "いいえ", "否"),
    "OK": ("OK", "OK", "确定"),
    "Save": ("Lưu", "保存", "保存"),
    "Cancel": ("Hủy", "キャンセル", "取消"),
}
