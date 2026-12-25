# HỆ THỐNG QUẢN LÝ NHÀ THÔNG MINH – SMART HOME

## 1. Giới thiệu

Ứng dụng quản lý nhà thông minh được xây dựng bằng Python và Qt Designer, cho phép điều khiển các thiết bị mô phỏng, giám sát thông số môi trường và dự báo thời tiết bằng AI.

## 2. Công cụ và thư viện sử dụng

- Python 3.13
- Visual Studio Code
- Qt Designer
- PyQt5
- NumPy, Pandas
- PyQtGraph
- SQLite
- Scikit-learn
- Requests

## 3. Các bước thực hiện

### Bước 1. Cài đặt môi trường lập trình

Cài đặt Python, Visual Studio Code và Qt Designer.

Mở Terminal trong VS Code và cài đặt thư viện PyQt5.

```bash
py -3.13 -m pip install PyQt5
```

### Bước 2. Thiết kế giao diện bằng Qt Designer

- Khởi động Qt Designer và chọn Main Window.
- Sử dụng QLabel để hiển thị hình ảnh và thông số.
- Sử dụng QPushButton để điều khiển bật/tắt thiết bị.
- Sử dụng QSlider để điều chỉnh độ sáng đèn.
- Sử dụng QComboBox để lựa chọn chế độ hoạt động.
- Sắp xếp các thành phần bằng Layout.
- Thiết lập thuộc tính objectName cho từng thành phần.
- Nhấn Ctrl + R để xem trước giao diện.
- Lưu giao diện với tên `giao diện.ui`.

### Bước 3. Chuyển đổi file .ui sang .py

Mở thư mục dự án bằng Visual Studio Code.

Chọn Terminal → New Terminal và thực hiện lệnh:

```bash
pyuic5 -x "giao diện.ui" -o GUI.py
```

Sau khi thực hiện thành công, file GUI.py được tạo ra chứa mã nguồn giao diện.

### Bước 4. Cài đặt các thư viện cần thiết

```bash
py -3.13 -m pip install -r requirements.txt
```

### Bước 5. Kết nối giao diện với chương trình xử lý

Trong file main.py, nhập lớp giao diện từ file GUI.py.

```python
from GUI import Ui_MainWindow
```

Khởi tạo giao diện và kết nối các sự kiện điều khiển.

```python
self.setupUi(self)
self.link_controls()
```

Xây dựng các chức năng xử lý trong từng file Python tương ứng.

| File | Chức năng |
|---|---|
| GUI.py | Giao diện được chuyển đổi từ Qt Designer |
| main.py | Khởi tạo và điều hành chương trình |
| dieu_khien.py | Điều khiển và mô phỏng thiết bị |
| controller.py | Quản lý trạng thái và tác vụ nền |
| charts.py | Hiển thị biểu đồ |
| data.py | Đọc dữ liệu CSV và API |
| storage.py | Lưu trữ dữ liệu SQLite |
| ai.py | Huấn luyện và đánh giá mô hình AI |
| panels.py | Xây dựng các cửa sổ chức năng |
| widgets.py | Xây dựng các thành phần giao diện |

### Bước 6. Chạy chương trình

Thực hiện lệnh sau trong Terminal:

```bash
py -3.13 main.py
```

## 4. Demo các chức năng của hệ thống

### 4.1. Điều khiển thiết bị

- Đèn: Bật/tắt và điều chỉnh độ sáng từ 0–100%.
- Quạt: Bật/tắt và điều chỉnh 3 cấp độ gió.
- Máy lạnh: Bật/tắt, điều chỉnh nhiệt độ từ 16–30°C và lựa chọn chế độ Cool, Dry, Fan.

### 4.2. Giám sát môi trường

- Hiển thị nhiệt độ, độ ẩm và nồng độ khí gas.
- Hiển thị biểu đồ theo thời gian.
- Cảnh báo khi khí gas vượt ngưỡng mô phỏng.
- Xem lịch sử và phát lại dữ liệu.

### 4.3. Dự báo thời tiết

- Thu thập dữ liệu thời tiết từ Open-Meteo API.
- Dự báo nhiệt độ và độ ẩm trước một giờ.
- So sánh hai mô hình Linear Regression và Random Forest.
- Đánh giá độ chính xác thông qua chỉ số MAE.

### 4.4. Lưu trữ dữ liệu

- Lưu lịch sử điều khiển thiết bị bằng SQLite.
- Lọc dữ liệu theo ngày.
- Xuất dữ liệu dưới định dạng CSV.

## 5. Hình ảnh demo

![Giao diện Smart Home](demo.png)

## 6. Lưu ý

- Chạy file main.py để sử dụng đầy đủ chức năng.
- Các thiết bị hiện đang hoạt động dưới dạng mô phỏng.
- Dữ liệu cảm biến trong nhà được lấy từ file CSV mẫu.
- Chức năng cập nhật thời tiết bằng API yêu cầu kết nối Internet.
- Khi chỉnh sửa giao diện, cần chuyển đổi lại file .ui sang GUI.py.
