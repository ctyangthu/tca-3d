# 台北市電腦公會 3D 建物

台北市電腦公會位於三傑大廈 3 樓（105608 台北市松山區八德路三段2號3樓，敦化南路一段口東南角）。這是大樓與周邊中崙街區的互動 3D 模型。

網站：https://ctyangthu.github.io/tca-3d/

- 三傑大廈 14 層逐層建模，3F 以橘色標示，可切換「3F 剖切」淡化 4 樓以上
- 周邊約 1 × 1.4 公里、1,230 棟建物，以及地下捷運路線（松山新店線、板南線）、臺鐵與高鐵、市民大道高架
- 五條步行路線：台北小巨蛋站 2 號出口、忠孝敦化站 8 號出口，以及台視、市立體育場、市民敦化路口三個公車站
- 參考 Google 3D 地圖的擬真配色：玻璃帷幕、磁磚與二丁掛外牆、騎樓、頂樓加蓋、水塔、行道樹、柏油路面、標線與斑馬線；深色模式是夜景，窗戶會亮燈。可切換回白色模型
- 滑鼠移到建物上會顯示名稱與樓層；支援手機與深色模式

## 檔案

| 路徑 | 用途 |
|---|---|
| `site/index.html` | 頁面本體（Three.js r128，從 CDN 載入） |
| `site/scene.json` | 建物、道路、捷運、公車站與步行路線，由 OSM 資料產生 |
| `tools/build_scene.py` | 把 Overpass API 的 JSON 轉成 `scene.json`，並沿 OSM 人行路網計算步行路線 |
| `tools/build_pages.py` | 把頁面包成完整 HTML，輸出到 `dist/` 給 GitHub Pages |

## 本機預覽

```bash
python3 -m http.server 4196 --directory site
```

## 更新 OSM 資料

到 [Overpass API](https://overpass-api.de/) 下載範圍 `25.0410,121.5443,25.0534,121.5542` 內的建物、道路、鐵道、捷運出口與公車站，存成 JSON，然後執行：

```bash
python3 -I tools/build_scene.py overpass.json site/scene.json
```

座標原點是 OSM 節點「臺北市電腦公會」（25.047914, 121.549368），x 向東、y 向北，單位公尺。

## 資料來源與授權

- 地址與公車路線：[臺北市電腦公會交通資訊](https://www.tca.org.tw/trans_info.php)
- 建物、道路、捷運與公車站：© [OpenStreetMap](https://www.openstreetmap.org/copyright) 貢獻者。`site/scene.json` 是 OSM 衍生資料，依 [ODbL](https://opendatacommons.org/licenses/odbl/) 授權。
- 沒有樓層資料的建物，高度依建物類型與面積估算，在白色模型中以淺灰色區分。
- OSM 在這一帶幾乎沒有外牆顏色資料，外牆與屋頂配色依建物類型和樓高推估，不是實際外觀。樹木中，敦化南北路等處的行道樹取自 OSM，公園與其他主要道路的樹是示意。步行時間以每分鐘 80 公尺換算，不含等紅燈的時間。
