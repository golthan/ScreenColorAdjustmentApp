<p align="center"><img src="docs/icon.png" width="128" alt="Icon ScreenTune"></p>
<h1 align="center">ScreenTune</h1>
<p align="center">Chỉnh màu cho mọi màn hình trên máy Windows, và giữ nguyên màu sau khi khởi động lại.</p>
<p align="center"><a href="README.md">English</a> | <b>Tiếng Việt</b></p>

![Tab Chỉnh màu](docs/color-vi.png)

## Tính năng

- **10 mẫu có sẵn.** Bấm một lần là dùng: làm việc, đọc sách, xem phim, chơi game…
- **Chỉnh tay từng màn.** Độ sáng, tương phản, gamma, nhiệt độ màu, đỏ, lục, lam, độ bão hòa và sắc màu.
- **Chỉnh theo cảm nhận.** Chọn điều bạn thấy, như "Tối quá" hay "Bị ám xanh dương". App tự chỉnh đúng mục theo từng nấc nhỏ và cho biết lý do.
- **Chỉnh thẳng trong màn.** Nếu màn cho phép, app đổi thông số của chính màn nên bạn không cần bấm nút trên màn. Phần còn lại chỉnh qua Windows.
- **Màu được giữ lại.** Mỗi thay đổi được lưu ngay. Với card đồ họa được hỗ trợ, app không cần chạy nền hay khởi động cùng Windows.
- **Cân màu bằng ảnh.** Chụp một ảnh có tất cả các màn bằng điện thoại, ScreenTune sẽ chỉnh cho chúng giống nhau.
- **Chỉnh theo.** Chỉnh một màn, các màn khác đổi theo.
- **Profile.** Lưu các bộ màu của riêng bạn và chia sẻ bằng một dãy mã ngắn.
- **An toàn.** Có hoàn tác, nút và phím tắt để về màu gốc, và bước xác nhận 15 giây khi chỉnh quá tối.
- **4 ngôn ngữ.** Anh, Việt, Nhật và Trung giản thể.

ScreenTune không thu thập dữ liệu và không cần tài khoản. Bản tải về không kết nối mạng.

## Cài đặt

Bạn cần Windows 10 64-bit (bản 2004 trở lên) hoặc Windows 11.

1. Tải `ScreenTune-1.2.0-setup.exe` ở [trang Releases](https://github.com/golthan/ScreenColorAdjustmentApp/releases/latest).
2. Mở file, chọn có tạo lối tắt ở menu Start và màn hình nền hay không, rồi bấm **Install**. Không cần quyền quản trị.

Bạn có thể đổi lối tắt sau ở tab **Settings** (Cài đặt).

Không muốn cài? Tải `ScreenTune-1.2.0-windows.zip`, giải nén vào một thư mục bạn sẽ giữ lâu dài rồi mở `ScreenTune.exe`.

App chưa có chữ ký số nên Windows có thể hiện "Windows protected your PC" và ghi không rõ nhà phát hành. Chỉ tải ScreenTune từ trang này. Bạn có thể so file với mã SHA-256 ghi ở trang Releases:

```powershell
Get-FileHash ScreenTune-1.2.0-setup.exe
```

## Hướng dẫn sử dụng

App mở lần đầu bằng tiếng Anh. Để đổi sang tiếng Việt, vào tab **Settings**, mục **Language**, chọn **Tiếng Việt**.

1. **Chọn một mẫu** ở tab **Chỉnh màu**. Nếu chỉ muốn đổi một màn, bỏ tích **Dùng mẫu cho mọi màn**.
2. **Chỉnh thêm.** Chọn màn trong danh sách rồi kéo các thanh trượt. Dải thử màu ở dưới giúp bạn đánh giá: nên thấy đủ 5 ô tối và 5 ô sáng.
3. **Hoặc chỉnh theo cảm nhận.** Ở tab **Theo cảm nhận**, bấm điều đang thấy khó chịu hoặc điều bạn muốn. Nếu lỡ quá tay, bấm nút ngược lại: các nấc nhỏ dần cho đến khi vừa ý.
4. **Đồng bộ các màn khác.** Chọn màn bạn ưng ý rồi bấm **Đồng bộ màu**. Tương phản không được chép, vì mỗi màn có thang riêng. Muốn các màn luôn đi cùng nhau, tích **Các màn khác chỉnh theo màn này**.
5. **Lưu profile.** Ở tab **Profile**, bấm **Lưu màu hiện tại…**. Muốn dùng lại thì bấm đúp vào profile đó.
6. **Chia sẻ profile.** Chọn profile, bấm **Sao chép mã** rồi gửi mã đi, ví dụ `ST1-DHQ5-ZZAP-CQ40-BYHK`. Người nhận bấm **Dán mã…**. Mã chỉ chứa màu, không có thông tin về máy của bạn, và không gồm tương phản.

Bạn có thể đóng app bất cứ lúc nào, màu vẫn giữ nguyên.

![Tab Profile](docs/profiles-vi.png)

### Cân màu các màn bằng ảnh

Hai màn cùng thông số vẫn có thể trông khác nhau. Ảnh chụp cho biết chúng lệch bao nhiêu.

1. Ở tab **Ảnh chụp**, bấm **Hiện bảng màu**. Mỗi màn hiện một bảng màu.
2. Làm tối phòng. Từ chỗ ngồi hằng ngày, chụp một ảnh thấy đủ mọi góc của mọi màn. Chạm giữ vào một ô trắng rồi giảm sáng đến khi ô trắng hơi xám.
3. Gửi ảnh gốc vào máy tính qua cáp hoặc dạng tệp, vì app chat thường nén ảnh. Thả ảnh vào tab **Ảnh chụp**. App nhận JPG, PNG, HEIC, và ảnh không rời khỏi máy bạn.
4. Chọn màn làm chuẩn rồi bấm **Đồng bộ màu**.
5. Muốn khớp hơn thì làm lại 1–2 lần.

Kết quả vẫn giữ khi bạn đổi mẫu hay kéo thanh trượt. Với mẫu rất ấm như **Buổi tối**, chụp lại khi đang dùng mẫu đó sẽ khớp hơn. **Đặt lại màn này** và **Khôi phục màu gốc** sẽ bỏ kết quả này.

Ảnh chỉ dùng để chỉnh màu trắng và độ bão hòa, không đổi độ sáng. Điện thoại không thay được máy đo màu.

### Về lại màu gốc

- Bấm **Khôi phục màu gốc**, hoặc
- nhấn **Ctrl+Alt+Shift+R** khi app đang mở, hoặc
- chạy `restore.bat` trong thư mục ScreenTune khi app đã đóng.

### Gỡ app

Đóng ScreenTune, rồi gỡ trong **Settings → Apps → Installed apps** của Windows. Màu gốc cũng được trả lại. Nếu dùng bản zip, hãy khôi phục màu gốc và bỏ tích các lối tắt, rồi xóa thư mục.

Thiết lập và profile vẫn nằm ở `%APPDATA%\SceenColorAdjustmentApp`; nếu không cần nữa thì xóa luôn thư mục đó.

## Mẫu có sẵn

Mọi mẫu dùng độ sáng 100% và giữ nguyên tương phản của màn.

| Mẫu | Nhiệt độ | Gamma | Độ bão hòa | Dựa trên |
|---|---|---|---|---|
| Trung tính | 6500K | 2.2 | 100% | [sRGB / D65](https://support.apple.com/en-ug/108321) |
| Ban ngày | 6500K | 2.0 | 100% | Ước lượng cho phòng sáng |
| Dịu mắt | 5500K | 2.2 | 100% | [Diễn đàn f.lux](https://forum.justgetflux.com/) |
| Buổi tối | 4200K | 2.2 | 100% | [Mức "fluorescent" của f.lux](https://www.ghacks.net/2009/04/06/computer-monitor-lighting-software-flux/) |
| Đêm khuya | 3400K | 2.2 | 100% | [Mức "halogen" của f.lux](https://www.ghacks.net/2009/04/06/computer-monitor-lighting-software-flux/) |
| Đọc sách | 5000K | 2.2 | 60% | Trắng D50 của giấy; độ bão hòa là ước lượng |
| Xem phim | 6500K | 2.4 | 100% | [Chuẩn xem Rec. 709](https://www.igorslab.de/en/all-around-the-topic-colors-part-2-monitor-basics/) |
| Chơi game | 6500K | 1.9 | 120% | Ước lượng |
| In ấn | 5000K | 2.2 | 100% | [Canon: chỉnh màn hình](https://ij.manual.canon/ij/webmanual/PrintStudioPro/W/1.2/EN/DPPG/dppg_2-06.html) |
| Đen trắng | 6500K | 2.2 | 0% | Bỏ màu để tập trung |

## Máy của bạn dùng được những gì

ScreenTune hỏi Windows xem từng màn hỗ trợ gì. Mục nào không dùng được sẽ bị khóa và có ghi lý do.

| Mục chỉnh | Điều kiện |
|---|---|
| Nhiệt độ màu, gamma, đỏ, lục, lam | Hầu hết máy tính |
| Độ bão hòa và sắc màu | NVIDIA GTX 10, AMD RX 400/500, Intel thế hệ 10 (Ice Lake) trở lên |
| Độ sáng, tương phản của màn rời | Bật DDC/CI trong menu của màn |
| Đỏ, lục, lam, độ bão hòa, sắc màu ngay trong màn | DDC/CI và màn cho máy tính chỉnh mục đó. Nếu không, Windows sẽ lo |
| Độ sáng màn laptop | Chỉnh qua Windows |

Cần biết:

- Hiện mới thử trên một máy: Windows 11, RTX 3060 và hai màn hình. Laptop và các card khác chưa được thử.
- Nếu máy không hỗ trợ độ bão hòa và sắc màu, Windows sẽ quên màu khi bạn đăng xuất. Khi đó ScreenTune thêm một bước nhỏ để đặt lại màu lúc đăng nhập.
- Muốn biết màn cho chỉnh những gì, bấm **Kiểm tra màn hình** ở tab **Cài đặt**. Mục có trong menu của màn chưa chắc máy tính đã chỉnh được.
- Nếu màn phản ứng lạ, bỏ chọn **Chỉnh màu thẳng trong màn nếu màn cho phép** ở tab **Cài đặt**.
- Hãy tắt HDR, Night Light và f.lux khi dùng ScreenTune, vì chúng cùng thay đổi màu.
- **Đồng bộ màu** ở tab **Chỉnh màu** chỉ chép thông số. Với hai tấm nền khác nhau, hãy cân thêm bằng ảnh.
- Ảnh chụp mới được thử với một chiếc iPhone.
- App chỉ chạy trên Windows, chưa có bản cho Mac hay Linux.

## Dành cho lập trình viên

App viết bằng Python và PySide6, gọi thẳng Windows qua `ctypes`. Bạn cần [Python 3.12 trở lên](https://www.python.org/downloads/).

- `run.bat` mở app từ mã nguồn. Lần đầu tải khoảng 150 MB.
- `build.bat` tạo bộ cài và file zip để phát hành. Cần có [Inno Setup 6](https://jrsoftware.org/isinfo.php).
- Để phát hành bản mới, đổi `VERSION` trong `tools/build.py`, commit rồi push một tag như `v1.0.1` có lời nhắn (`git tag -a`). GitHub sẽ tự đóng gói cả hai file và đăng Release kèm lời nhắn đó.

Để chạy test:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

Bộ test dùng màn hình giả nên không đổi màu máy bạn. Các script trong `tools` thì có đổi màu màn thật trong thời gian ngắn.

## Tác giả

Làm bởi [Golthan](https://github.com/golthan).

## Giấy phép

[MIT](LICENSE). Bạn được dùng, sửa và chia sẻ ScreenTune, miễn là giữ nguyên dòng ghi bản quyền. Bản tải về cho Windows có kèm Qt và PySide6 theo giấy phép LGPL phiên bản 3; xem thư mục `licenses` trong đó.
