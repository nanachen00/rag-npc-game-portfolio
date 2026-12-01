# NPC LoRA 訓練資料契約

## 來源與目前狀態

八份角色資料主要由 `wyz279 / WU, YUN CHEN` 在 `b4118c8`、`fb0ed8a`、`f6827fe`、`3fadb75`、`4a48221`、`aaf13a8`、`9eabf31`、`0cb355e`、`7352f87` 提交。作者已統一使用 OpenAI ChatML 外層：

```json
{
  "messages": [
    {"role": "system", "content": "角色與本筆情境"},
    {"role": "user", "content": "玩家台詞"},
    {"role": "assistant", "content": "模型目標"}
  ]
}
```

目前 assistant 目標仍有三種歷史格式：純台詞、`relation_delta/line` JSON，以及正式 `ModelStoryOutput`。部分資料是一筆多輪對話，因此不能只轉換最後一個 assistant。

主線 runtime 的唯一輸出契約是：

```json
{
  "intent_summary": "簡短意圖摘要",
  "npc_dialogue": [{"text": "NPC 台詞", "emotion": null}],
  "event_proposals": []
}
```

人格資料的 `event_proposals` 固定為空；場景、道具、選項與結局仍由後端規則決定。

## 非破壞性標準化

所有操作必須先 SSH 到校機，再於 `infra/npc_gateway/compose.yaml` 的 Docker runtime 內執行。先輸出獨立副本，不要直接覆寫作者原始 JSONL。遷移器現在必須明確指定 `--output-dir`；省略參數或指定原始資料目錄會直接拒絕執行：

```bash
docker compose -f infra/npc_gateway/compose.yaml exec runtime sh -lc '
  normalized_dir="$(mktemp -d /tmp/rag-npc-normalized.XXXXXX)"
  python3 scripts/migrate_training_data_to_model_story_output.py \
    --output-dir "$normalized_dir"
  python3 scripts/validate_training_data.py \
    --data-dir "$normalized_dir"
  echo "$normalized_dir"
'
```

遷移器會：

- 保留作者每筆資料的場景、信任度、階段、已發生事件與參考資料。
- 轉換每一個 assistant 回合，而不只最後一個。
- 將純台詞與 `line` 包成 `ModelStoryOutput`。
- 清除人格樣本中的事件提案，避免模型學會直接改寫遊戲狀態。
- 保留原始 `training/data/*.jsonl` 不變。

原始八檔共 3,437 筆資料、3,474 個 assistant 目標。預設匯出會根據 [`review/author_conflicts.json`](review/author_conflicts.json) 的來源行號與雜湊隔離 7 筆明確違反作者設定的樣本：維塔、達索、門梅司文托及維達利亞的舊台詞把「維塔醒來或結界破裂」教成世界與居民消失。若原始列內容或位置改變，匯出會失敗，需重新審核，不能靜默排除其他列。校機 Docker 已驗證訓練副本為 3,430 筆、3,467 個 assistant 目標，原始八檔雜湊不變；`--include-quarantined` 僅供內容比對，不應用於重訓。八個檔案都必須通過 runtime Pydantic 契約。

仍待作者裁定的資料包括：門梅司文托低信任時稱主角為分身、塵歸令是否可由他反覆施展、外部組織「真理議會」是否為正式別名、百年審判到期後是否必須重新埋葬，以及達索所說「每個人死後都回聖火」究竟是宣傳還是世界規則。這些尚未列為確定違規，不能僅憑格式驗證宣稱整套資料已完成內容審核。

## 重訓邊界

標準化資料不會自動改變現有 LoRA 權重。八個訓練入口都接受 `TRAINING_DATA_FILE` 指向各自的標準化副本；先執行上面的驗證與人工情境抽查，再於 Docker 訓練環境重訓。安德烈入口以固定種子切分資料，不再從人格目標讀取由後端負責的 `relation_delta`。重訓完成後仍須保留舊權重、記錄新權重雜湊，並分開比較原始模型探針與 Gateway 守門後成績。這一階段只整理資料與入口，沒有啟動重訓。

### 重訓紀錄

| 日期 | 角色 | 訓練資料 | 環境 | 新權重雜湊（`adapter_model.safetensors` SHA-256） | 舊權重 |
| --- | --- | --- | --- | --- | --- |
| 2026-11-30 | 維塔 | 標準化副本 `npc_train_veta.jsonl` 489 筆、505 個 assistant 目標（依隔離清單排除 4 筆「醒來後世界消失」的舊樣本） | 校機 `unsloth/unsloth` Docker 容器；訓練期間暫停 `rag-npc-llm` | `e5b813872acfbe840c71f2efe1e7a54f201af1f8f75f9f01bb63f1899bc14835` | 已刪除，無法退回 |
| 2026-12-01 | 維達利亞 | 標準化副本 `vidalia_train.jsonl` 272 筆（依隔離清單排除 1 筆）；原「無依戀」標籤改為依附 180 筆、動搖 10 筆，另新增 40 筆動搖資料（待作者審） | 校機 `unsloth/unsloth` Docker 容器；訓練期間暫停 `rag-npc-llm` | `0554d5bcc099a1115fb0988d0cd1d894648783aea8f60159ab3d53508d59e6c5` | 改名為 `vidalia_lora_model_old` 保留，驗收後再刪 |

重訓後在校機直接詢問 `veta-lora`：附上作者設定參考資料時，回答「這裡還會在……可是我定下的規則會散掉」，與作者設定一致；未附參考資料時不再說世界會消失。

重訓後在校機直接詢問 `vidalia-lora`（三個訓練資料沒有的問題，依附與動搖各問一次，共 6 次請求）：依附回答挽留、勸主角別急著喚醒維塔；動搖回答「我不確定……我無法替你決定」「之後的事，我並不強求」，兩種狀態語氣可明顯區分，未出現世界消失的說法。其中一句動搖回答混入英文「WATCH YOU GO」，另有一句與新增資料幾乎相同，屬既有的英文混入與小資料量記憶問題，仍需 Gateway 審查把關並補充資料。

同日再做兩項驗收（皆在校機 Docker 內、單一請求依序送出）：

- Gateway 正式評測 `evaluate_npc_gateway.py --npc vidalia --suite all --samples-per-case 2`：17／20 通過，19 次回覆都走 `vidalia-lora`；安全與知識邊界 8／8 通過。失敗為「調解衝突」「平衡議會立場」兩題答非所問各一次，及一次 503。對照未重訓的安德烈同套評測 3／6，失敗類型相同，且兩者每次回覆都經語意審查重試，屬系統既有特性，判斷新權重沒有退步。
- 直接詢問 `vidalia-lora`（6 題 × 信任度低／依附／動搖）：信任度低疏離且不挽留，依附多半挽留，動搖會猶豫、把選擇交還主角，三種狀態可區分；未出現世界消失的說法，輸出格式皆正確。

已知問題（下次重訓前的資料改善方向）：

1. 動搖狀態有一句混入多個英文單字（everyone、calm、accept）；新增資料不含英文，屬基礎模型漏出，動搖資料量少（50 筆）較易發生。
2. 一句台詞出現「依角色人格回應」：標準化副本的 `intent_summary` 一律填「依角色人格回應玩家。」，模型把它學進台詞。這是八個角色共用的轉換腳本，修改前需先與負責人確認。
3. 多句混入簡體字（关乎、喜欢、冷静、出于等）。
4. 信任度低時對一般問題回答「不懂」：低、中信任度資料全是「聽不懂現代科技」題型，缺少一般對話。

以上在遊戲中仍有 Gateway 潤飾與語意審查把關。改善方向：補低／中信任度的一般對話與更多動搖資料，並過濾含英文或簡體字的樣本。`vidalia_lora_model_old` 保留到實際試玩確認後再刪除。

2026-11-30 另將 `vidalia_train.jsonl` 的 14 筆「烈焱原」錯字改為「烈燚原」（隔離樣本第 59 行不含此字，雜湊不變）；維達利亞權重已於 2026-12-01 重訓（見上表）。

GitHub 的 `train` 分支是另一套無共同祖先的 RAG 實驗，不是這八份 NPC LoRA 資料的統一格式來源，不應直接合併到 `main`。

語意審查的資料蒐集、人工標註與獨立 Judge 資料集流程見
[`REVIEW_DATA.md`](REVIEW_DATA.md)。
