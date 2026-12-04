# Demo Guide

這份文件只保留目前 2D Demo 的啟動、展示與驗證方式。歷史 3D 原型不在展示路線中。

## 1. Demo 範圍

- 8 個固定場景與 Tiled 可走區。
- 6 位地圖 NPC、艾倫通訊與維塔試煉。
- 命脈之泉／符石林兩條初期調查線。
- 邊境三種選擇、記憶圖書館、關係與道具狀態。
- 長眠、醒來、新夢、塵歸、篡夢 5 種結局。
- 自由文字、瀏覽器語音輸入、角色語音、地圖、手記與重新載入承接。

GPU 不是固定故事的必要條件。沒有 ModelGateway 時會使用規則式 fallback；畫面仍應標示實際 generation mode。

## 2. 本機啟動

需求：Python 3.12、Node.js 20.9+。

終端 A：

```bash
python3.12 -m venv .venv
./.venv/bin/pip install -r requirements-dev.txt
./.venv/bin/uvicorn backend.main:app --reload --port 8300
```

終端 B：

```bash
cd frontend
npm ci
npm run dev
```

開啟 <http://localhost:3200>。前端 API 預設為 <http://localhost:8300>；如需修改，將 `frontend/.env.example` 複製為 `.env.local`。

## 3. 五分鐘展示路線

1. 在鳴霖入口與安德烈交談，沿路前往平衡議會。
2. 與維達利亞會合，展示固定故事選項與一輪自由輸入。
3. 打開 `M` 旅途地圖與 `J` 調查手記，說明玩家只看得到已揭露內容。
4. 前往命脈之泉或符石林，走近地標按 `E` 調查。
5. 展示場景切換、NPC emotion 對應的肖像／地圖角色動畫，以及重新整理後承接狀態。
6. 說明後段流程會保存道具、關係與選擇，並由後端門檻決定五種結局。

建議展示時直接說明：固定分支可在無 GPU 環境重播；GPU LoRA 用於角色化自由對話，不負責改寫世界事實。

## 4. 操作

| 操作 | 功能 |
| --- | --- |
| WASD／方向鍵／點地面 | 移動 |
| E／點人物或地標 | 互動 |
| M | 旅途地圖 |
| J | 調查手記與背包 |
| Q／R／右鍵 | 轉向 |
| 滾輪／＋／－／雙指 | 縮放 |
| Esc | 關閉目前面板 |

## 5. 驗證

```bash
python3 -m pytest -q
node --experimental-strip-types --test tests/frontend/*.test.ts
cd frontend && npm run build
```

若修改模型、Gateway 或故事整合，正式後端回歸需在 GPU 主機的專案 Docker 容器內執行。不要為一般 Demo 啟動或重載模型。

## 6. 常見問題

| 現象 | 檢查 |
| --- | --- |
| 前端顯示無法連線 | 後端是否監聽 8300；`NEXT_PUBLIC_API_URL` 是否正確。 |
| 顯示規則式劇情 | 未設定或無法連到 `MODEL_GATEWAY_URL`；固定主線仍可玩。 |
| 重整後回到入口 | 連續座標不保存；故事、場景與調查進度會保存。 |
| 語音沒有播放 | 瀏覽器支援、權限或後端 TTS 設定不足；文字回合不應受影響。 |
| 選項衝突 | 前端狀態版本已落後；同步最新 state 後重新選擇。 |

## 7. GPU 模式

GPU runtime 不在本機直接啟動。請依 [GPU Model Gateway](GPU_MODEL_GATEWAY.md) 先 SSH 到指定主機，再使用 `infra/npc_gateway/compose.yaml`；port 只綁 loopback，透過 SSH tunnel 提供給遊戲後端。
