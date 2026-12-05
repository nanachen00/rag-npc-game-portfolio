# RAG NPC Game｜多角色 AI 互動敘事 RPG

以 **Next.js／Phaser 2D** 呈現探索世界，以 **FastAPI＋SQLite** 維護權威遊戲狀態，並透過 **Docker Compose、vLLM 與 8 組 NPC LoRA** 提供角色化自由對話。

> A server-authoritative interactive RPG with a FastAPI game backend, Phaser 2D client, and Dockerized multi-LoRA inference gateway.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16.4-black?logo=next.js)
![vLLM](https://img.shields.io/badge/vLLM-0.31.0-6C63FF)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

![平衡議會 2D 遊戲畫面](docs/images/gameplay-council.jpg)

## 專案亮點

| 項目 | 工程實作 |
| --- | --- |
| 多角色模型路由 | 共用 `Qwen2.5-7B-Instruct-AWQ` 基礎模型，依 `npc_id` 路由 8 組 LoRA adapter。 |
| GPU Runtime | vLLM 0.31.0 與 FastAPI Gateway 由 Docker Compose 管理；僅綁 loopback，模型與快取以 Volume 持久化，並設健康檢查。 |
| 權威遊戲後端 | 模型只能提出對話與事件候選；場景、道具、關係值、分支與結局由後端驗證後才寫入。 |
| 資料一致性 | `action_id` 支援冪等重送，`state_version` 防止過期狀態覆寫；回合結果以 SQL transaction 原子提交。 |
| 可玩內容 | 8 個固定場景、角色對話、調查手記、道具與 5 種結局；沒有 GPU 時仍可用規則式 fallback 完成主線。 |
| 模型安全與評測 | 31 個案例各抽樣 3 次的整體守門評測為 93／93；另保留 53／72 的原始 LoRA probe，避免把 Gateway 安全性誤寫成模型本身品質。 |

> 評測數字是 2026-11-26 的版本化快照。系統評測包含 LoRA、語意 reviewer 與後端政策；原始模型指標必須分開解讀。完整紀錄見 [模型評測](docs/qa/model-evaluation/2026-11-22.md)。

## 為什麼這個架構值得注意

LLM 不直接控制遊戲狀態。自由對話先由指定 NPC LoRA 產生草稿，再由共享模型進行結構化語意審查；最後仍須通過後端 allowlist 與規則驗證。即使模型逾時、格式錯誤或聲稱取得不存在的物品，既有存檔也不會被改壞。

```mermaid
flowchart LR
    Player[玩家] --> UI[Next.js + Phaser 2D]
    UI --> API[FastAPI Game API]
    API --> O[GameOrchestrator]

    O -->|固定選項| Story[Author-bounded Story]
    O -->|自由對話| Gateway[FastAPI ModelGateway]
    Gateway --> VLLM[vLLM]
    VLLM --> Model[Qwen2.5-7B-AWQ + 8 LoRA]
    Model --> Review[Base-model Semantic Review]

    Story --> Rules[ProposalResolver + Rules]
    Review --> Rules
    Rules -->|核准| DB[(SQLite / SQLAlchemy)]
    Rules -->|拒絕| Safe[Fail-closed Response]
    DB --> View[Player-safe State]
    Safe --> View
    View --> UI
```

詳細責任邊界與回合流程見 [系統架構](docs/ARCHITECTURE.md)。

## 遊戲內容

玩家從鳴霖出發，調查命脈之泉與符石林，再前往烈燚原、流塵谷、邊境廢墟、記憶圖書館與維塔所在的泉源。玩家的調查、回報、關係與道具會影響最後可選的結果：

- 長眠
- 醒來
- 新夢
- 塵歸
- 篡夢

固定故事節點可重播並由 API 驗證；自由對話負責角色表現，不可自行解鎖場景、發放道具或宣布結局。

![流塵谷 NPC 對話畫面](docs/images/gameplay-dialogue.jpg)

## 技術棧

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16、React、TypeScript、Phaser 4、Tiled maps |
| Backend | Python 3.12、FastAPI、Pydantic、SQLAlchemy Async、Alembic |
| Persistence | SQLite；Repository pattern、transactional turn commit |
| Model Gateway | FastAPI、strict JSON schema、semantic review、bounded retry |
| Inference | vLLM 0.31.0、Qwen2.5-7B-Instruct-AWQ、8 NPC LoRA adapters |
| Runtime | Docker Compose、loopback networking、persistent cache／logs、health check |
| Quality | Pytest、Node test runner、Next.js production build、故事／模型評測腳本 |

## 快速啟動（不需要 GPU）

需求：Python 3.12、Node.js 20.9+。

啟動後端：

```bash
python3.12 -m venv .venv
./.venv/bin/pip install -r requirements-dev.txt
./.venv/bin/uvicorn backend.main:app --reload --port 8300
```

另一個終端啟動前端：

```bash
cd frontend
npm ci
npm run dev
```

開啟 <http://localhost:3200>。未設定 `MODEL_GATEWAY_URL` 時使用規則式 fallback；存檔預設寫入 `data/game.db`。

完整展示路線與常見問題見 [Demo Guide](docs/DEMO_GUIDE.md)。GPU 模型只允許在指定 GPU 主機透過 Docker 執行，操作方式見 [GPU Model Gateway](docs/GPU_MODEL_GATEWAY.md)。

## 驗證

非 GPU 檢查：

```bash
python3 -m pytest -q
node --experimental-strip-types --test tests/frontend/*.test.ts
cd frontend && npm run build
```

模型、Gateway 或故事整合變更的正式回歸必須在 GPU 主機的專案 Docker 容器內執行；不要在 host virtualenv 直接載入 vLLM 或權重。

```bash
ssh nccu-gpu
cd /home/team115_1/rag-npc-game
docker compose -f infra/npc_gateway/compose.yaml exec runtime \
  python3 -m pytest -q
```

模型評測刻意拆成兩層：

- `guarded`：驗證 LoRA 路由、語意 reviewer、知識邊界與後端政策的整體行為。
- `model-probe`：強制使用模型來源，觀察原始 LoRA 的角色一致性與格式穩定度。

## Repository 導覽

```text
backend/                 FastAPI API、回合協調、規則與資料庫
frontend/                Next.js／Phaser 2D 遊戲與靜態資產
gpu_gateway/             多 NPC LoRA 路由與語意審查
infra/npc_gateway/       Dockerfile、Compose 與 GPU runtime 設定
training/                八位角色的資料、契約與離線訓練 notebook
rag/                     經審核的角色知識片段
migrations/              Alembic schema migrations
tests/                   API、交易、故事、Gateway 與前端邏輯測試
scripts/                 評測、資料驗證與維運工具
docs/                    架構、Demo、模型契約與素材來源
```

## 核心文件

- [現行系統架構](docs/ARCHITECTURE.md)
- [Demo 啟動與展示](docs/DEMO_GUIDE.md)
- [GPU Model Gateway](docs/GPU_MODEL_GATEWAY.md)
- [ModelGateway HTTP 契約](docs/MODEL_GATEWAY_CONTRACT.md)
- [世界與遊戲設計](docs/GENERATIVE_WORLD_DESIGN.md)
- [訓練資料契約](training/README.md)
- [模型評測紀錄](docs/qa/model-evaluation/2026-11-22.md)

## 目前邊界

- 專案尚未授權公開部署；GPU port 只綁 `127.0.0.1`，從本機以 SSH tunnel 存取。
- NPC 自由對話依角色、進度與問題選取經審核的世界觀片段，並帶入可用的 SQL 知識與近期記憶。片段檢索使用主題詞與同義詞。
- 主流程採固定場景圖庫與後端權威分支，不宣稱為完全由 LLM 自主生成的世界。
- 歷史 3D／Hunyuan3D 程式仍保留作實驗與技術紀錄，但不屬於目前 2D Demo 的必要依賴。
