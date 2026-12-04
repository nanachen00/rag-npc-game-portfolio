# 現行系統架構

本文件只描述 `main` 上可執行的系統。目標設計、歷史實驗與未接入功能不混入現況圖。

## 1. 系統邊界

```mermaid
flowchart TB
    subgraph Client[Client]
        UI[Next.js + React UI]
        Game[Phaser 2D World]
        Assets[Scenes / Tiled Maps / NPC / Audio]
        Assets --> Game
        Game --> UI
    end

    subgraph GameBackend[Authoritative Game Backend]
        API[FastAPI]
        Orchestrator[GameOrchestrator]
        Planner[Story Planner]
        Resolver[ProposalResolver + Rules]
        Projection[Player-safe Projection]
        Repo[Repository]
        DB[(SQLite)]

        API --> Orchestrator
        Orchestrator --> Planner
        Planner --> Resolver
        Resolver --> Repo
        Repo --> DB
        DB --> Projection
    end

    subgraph GPURuntime[Optional GPU Runtime · Docker]
        Gateway[FastAPI NPC Gateway]
        Router[8-route LoRA Router]
        Reviewer[Semantic Reviewer]
        VLLM[vLLM 0.31.0]
        Base[Qwen2.5-7B-Instruct-AWQ]

        Gateway --> Router
        Router --> VLLM
        VLLM --> Base
        Gateway --> Reviewer
    end

    UI -->|HTTP JSON| API
    Projection --> UI
    Planner -. MODEL_GATEWAY_URL .-> Gateway
```

GPU runtime 是可選依賴。沒有連線時，遊戲使用 deterministic planner，仍可完成固定故事與五種結局。

## 2. 一個回合如何執行

1. 前端送出 `session_id`、`action_id`、`expected_state_version` 與玩家行動。
2. Orchestrator 先處理 action 重播、版本衝突、角色是否在場及選項是否合法。
3. 固定故事由 author-bounded definition 建立提案；自由對話才呼叫 ModelGateway。
4. 模型輸出先驗證 strict schema，再經語意 reviewer；它仍只是 `StoryProposal`。
5. `ProposalResolver` 逐項檢查場景、物品所有權、故事條件、關係與結局門檻。
6. Repository 在單一 transaction 中保存狀態、事件、對話、記憶、稽核與 action 結果。
7. API 只回傳移除私有記憶、隱藏旗標及內部數值的玩家投影。

## 3. 一致性與失敗語義

| 問題 | 處理方式 |
| --- | --- |
| 網路中斷後重送 | 同一 `action_id` 與內容回傳已保存結果，不重複加回合或發物品。 |
| 相同 ID、不同內容 | 回傳 conflict，不執行第二份內容。 |
| 過期畫面提交 | `state_version` 不一致時回傳 conflict，避免 lost update。 |
| 模型逾時／格式錯誤 | 有界重試後 fail closed；不提交半個回合。 |
| 模型宣稱未核准結果 | 客觀效果以 Resolver 為準，未核准台詞被抑制或改為確定性系統文字。 |
| 資料庫寫入失敗 | transaction rollback，不留下只更新一半的狀態。 |
| GPU 不可用 | 固定故事與規則式對話仍可執行；不把 fallback 偽裝成模型成功。 |

## 4. 模型與遊戲權責

```text
玩家文字
  └─> 指定 NPC LoRA 產生角色草稿
       └─> 共享基礎模型做語意分類／必要修訂
            └─> Pydantic 驗證結構
                 └─> 後端規則決定可成立的效果
```

模型可以：

- 依角色設定產生對話。
- 回傳受限 emotion cue，供前端映射到 allowlist 動畫。
- 提出白名單內的候選操作。

模型不可以：

- 直接修改資料庫或 `GameState`。
- 自行創造物品、解鎖場景或選擇結局。
- 讀取其他 NPC 的私有記憶或未揭露作者設定。
- 輸出任意前端座標、動畫名稱或可執行程式。

## 5. 持久化資料

| 類型 | 主要資料 |
| --- | --- |
| 權威狀態 | Session、場景、背包、故事節點、關係、版本與結局狀態。 |
| 冪等紀錄 | action digest、完成結果與 proposal decision audit。 |
| 歷史 | 已成立事件、對話與旁白。 |
| NPC context | 版本化角色設定、知識、個別記憶、目標與承諾。 |
| 非同步工作 | 場景圖片／3D 資產 job；不影響主要文字回合的原子性。 |

實際 schema 以 `backend/database/models.py` 與 `migrations/versions/` 為準。

## 6. 主要程式入口

| 責任 | 位置 |
| --- | --- |
| HTTP API 與服務組裝 | `backend/main.py`、`backend/api/` |
| 回合協調 | `backend/orchestration/game_orchestrator.py` |
| 固定故事與選項 | `backend/content/demo_story.py` |
| 提案驗證與效果套用 | `backend/modules/proposal_resolver.py`、`backend/rules/` |
| 資料庫交易 | `backend/database/repository.py` |
| 玩家安全投影 | `backend/schemas/player_view.py` |
| 模型 adapter | `backend/generation/` |
| GPU Gateway 與路由 | `gpu_gateway/` |
| GPU 容器 | `infra/npc_gateway/` |
| 2D UI 與地圖 | `frontend/app/page.tsx`、`frontend/components/MinglinGame.tsx` |

## 7. 部署與安全邊界

- 遊戲後端不載入 CUDA、Torch、Transformers 或 LoRA 權重。
- GPU 模型與 Gateway 只能在指定主機的 Docker runtime 執行。
- vLLM 與 Gateway host port 綁定 `127.0.0.1`，不直接公開到網際網路。
- 模型、Hugging Face cache、vLLM cache 與 runtime log 使用持久化 Volume。
- Compose health check 會確認 Gateway ready 且 8 條 NPC route 已註冊。

模型部署細節見 [GPU Model Gateway](GPU_MODEL_GATEWAY.md)，輸入輸出 schema 見 [ModelGateway Contract](MODEL_GATEWAY_CONTRACT.md)。
