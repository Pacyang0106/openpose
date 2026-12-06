# 共振之境 · OpenPose 動作轉頻率

使用原版 CMU OpenPose BODY_25 多人關節點，將姿勢對應到固定 Hz。瀏覽器顯示骨架與沙粒示意，並使用 Web Audio 產生單一正弦波。

## 快速開始

下載專案後，使用 Python 3.9 以上即可啟動合成骨架示範。

    git clone https://github.com/Pacyang0106/openpose.git
    cd openpose
    python3 server.py --mode demo

在 Chrome 開啟 http://127.0.0.1:8766/，點「啟用聲音輸出」。合成姿勢每七秒切換，預設音量 8%。也可雙擊 Mac 的「開啟骨架示範.command」啟動服務，再開啟上述網址。

## 模型與執行環境

下載並驗證 BODY_25 原版模型權重。

    python3 download_models.py

模型設定與授權文字位於 models，權重來源與 SHA-256 記錄於 models/manifest.json。原版 OpenPose 程式與模型的使用條件請參閱隨附授權。

真人攝影機模式需要另行依官方指引安裝 OpenPose 及 Python binding。獨立 Python 環境、編譯來源與二進位檔依使用電腦建立。

已設定完成的本機 Mac 可雙擊「開啟真人OpenPose.command」，網頁就緒後會自動開啟 http://127.0.0.1:8767/。使用時保持終端機視窗開啟。首次使用請允許終端機存取相機，網頁的「啟用／重新連接鏡頭」可在首次開啟失敗後重試。點「啟用聲音輸出」開始發聲。

此 Mac 啟動檔使用 .runtime/bin/python 和 vendor/openpose/build/python。另一台電腦可使用以下的 Python API 或 JSON 輸入方式，指定自己的安裝路徑。

## 真人模式 A · 原版 OpenPose Python API

取得原版 OpenPose，依官方指引編譯時啟用 BUILD_PYTHON。使用與 pyopenpose 相容的 Python 安裝 requirements.txt，避免混用不同 Python 版本的 binary binding。

    python -m pip install -r requirements.txt
    python server.py --mode native --openpose-python "/path/to/openpose/build/python" --models "/path/to/openpose/models" --camera 0

OpenCV 讀取攝影機，WrapperPython 推論所有人的 BODY_25 關節點，瀏覽器顯示疊加影像。攝影機權限需授予執行 Python 的終端機或應用程式。外接鏡頭可改 --camera 1 等編號。

Windows 的 --openpose-python 指向 python/openpose/Release，並將 OpenPose 的 bin 與 x64/Release 加入 PATH，以找到 DLL。模型目錄需含 pose/body_25/pose_deploy.prototxt 與 pose_iter_584000.caffemodel。

Mac CPU 推論速度需實測，無法預先保證即時幀率。可先測 --net-resolution=-1x256。Windows／Linux 搭配相容 NVIDIA GPU 是原版支援的加速路徑。

## 真人模式 B · 原版 OpenPose 執行檔的即時 JSON

可使用原版 Windows portable demo 或已有的 OpenPose 執行檔。此方式不需要 Python binding，網頁顯示彩色骨架，保留 OpenPose 影像視窗供檢查。

先啟動橋接，目錄使用絕對路徑。

    python server.py --mode json --json-dir "/path/to/live-keypoints" --width 640 --height 480

再從 OpenPose 根目錄啟動以下命令。Windows 將 ./build/examples/openpose/openpose.bin 改成 bin/OpenPoseDemo.exe。

    ./build/examples/openpose/openpose.bin --camera 0 --camera_resolution 640x480 --model_pose BODY_25 --keypoint_scale 0 --write_json "/path/to/live-keypoints"

--keypoint_scale 0 使用原始影像像素，--width／--height 必須與攝影機實際輸入尺寸一致。橋接只處理啟動後新寫入的影格。OpenPose 持續寫入 JSON，長時間展出需定期清理舊檔，橋接本身不刪除影格。

## 姿勢與頻率

| 檔位 | 參考動作 | 人數 | 測音頻率 |
| --- | --- | --- | --- |
| 01 | 上下托腮 | 2 | 220 Hz |
| 02 | 兩人合成愛心 | 2 | 330 Hz |
| 03 | 四人展臂 | 4 | 440 Hz |
| 04 | 三人愛心 | 3 | 550 Hz |
| 05 | 四人探頭 | 4 | 660 Hz |

附件的愛心照片與線稿歸為同一類，托腮照片與線稿也歸為同一類。config.json 是依圖片手工建立的示意骨架，尚未透過真人資料驗證。

固定展場攝影機與觀眾站位，所有人面向鏡頭，肩、肘與腕需露出。在「頻率與姿勢校正」中選對應的「記錄姿勢」，可用當下真人骨架取代各組模板。多人前後重疊會遮擋肩與手臂，可能需要錯開站位。人數或可信關節不足時，程式會靜音。

記錄後請測試正確姿勢、自然站立、相近姿勢及離開畫面。config.json 的 match_threshold 預設 0.48，越低越嚴格。match_margin 預設 0.09，太相近的候選會被拒絕，需用真人測試參數。

## 演算法

1. 過濾非有限座標、低可信關節與不完整人物。每人至少需要指定 11 點中的 7 點，且頸和雙肩可靠。
2. 以群體肩膀中心平移，平均肩寬縮放，保留人物相對位置。
3. 使用肩、肘、腕、頸、鼻、髖的可信度加權座標誤差。
4. 枚舉最多四人的人物配對，同時比較鏡像及左右關節交換，人數必須相符。
5. 結合平均誤差與最差個人誤差，檢查門檻和次佳候選的差距。
6. 同一動作連續成立 0.6 秒後鎖定 Hz。新動作須重新維持，姿勢不符時淡出音量。
7. 影格超過 1.2 秒未更新會失效。瀏覽器服務失聯、切換分頁時淡出聲音。

正弦波為 y(t) = A × sin(2πft)。切換保持同一個 oscillator，振幅短漸變避免突跳。比對在 pose_engine.py，鏡頭與 HTTP 在 server.py，聲音在 web/app.js。頻率和模板以原子替換寫入 config.json。

## 實體板接線與限制

電腦音訊輸出 → 擴大機 → 與板子固定的振動器 → 克拉尼板。

預設頻率用於測音，需先掃頻找出實體板的共振頻率，再填回網頁儲存。沙粒成形時間依板材、固定方式、振動器與沙量而異。螢幕的五個預設節線為視覺示意，實體紋路需另外測試。

BODY_25 不辨認手指接觸，遮擋的手臂也無法直接判定愛心閉合。這版辨認的是多人關節配置。

## 測試

    python3 -m unittest discover -s . -p "test_*.py" -v

檢查模板分類、縮放平移不變性、鏡像、人物順序、人數錯誤、可信度、模糊候選、維持時間與影格中斷。

## 官方資料

- 安裝 https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/doc/installation/0_index.md
- Python API https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/examples/tutorial_api_python/01_body_from_image.py
- BODY_25 與 JSON https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/doc/02_output.md

## 本機安裝紀錄

原版 OpenPose commit 5c5d96523ef917bd30301245fdc8343937cae48d。模型權重 MD5 與原專案完全一致。為支援目前 macOS 與 Python，使用 pybind11 2.13.6、Caffe Protobuf 函式介面相容修正，以及專案內 Boost 列舉底層型別修正。獨立環境 C++ 執行庫固定為 16.x。模型來源與雜湊在 models/manifest.json。以下驗證工具可在完成原版安裝後重新產生本機驗證影像與結果。

重跑照片驗證可執行下列命令，將 IMAGE_PATH 換成圖片路徑。

    .runtime/bin/python verify_openpose.py IMAGE_PATH
