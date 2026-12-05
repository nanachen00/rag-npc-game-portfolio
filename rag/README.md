# NPC RAG starter corpus

`corpus/npc_knowledge.jsonl` 是經來源審核的角色知識集。後端先依 NPC、設定版本、回合和揭露條件篩選。自由對話再比對玩家問題與片段的 `keywords`，將最多兩筆符合的片段放入 `target_context.knowledge`。未命中時，模型仍會收到原有的近期記憶與遊戲上下文。

目前使用詞語和同義說法比對。新增資料時遵循以下原則。

- 一筆只包含一個可追溯主題，保留 `source_id` 與 `source_locator`。
- `keywords` 放入主題名稱及常見改問法。避免把角色名本身當成檢索詞，讓玩家單純稱呼 NPC 時也能正常閒聊。
- 不把訓練樣本中的敘事自動升格為 canon。
- 未確認內容要明寫成未知邊界，不能補成肯定事實。
- `npc_ids` 只能列出確實獲授權的角色；秘密不得標成 `public`。
- 提升 `canon_version` 時同步更新角色 `setting_version` 與測試。

目前包含維達利亞、門梅司文托的公開片段，以及維塔的醒來設定。維塔片段需要由後端確認玩家已到達命脈之泉源頭。新揭露條件需有後端對應判斷。
