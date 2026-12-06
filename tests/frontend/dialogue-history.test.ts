import assert from "node:assert/strict";
import test from "node:test";
import {
  backupLegacyConversation, conversationMessages, lastReplyVoiceLines,
  migrateDialogueOwnership, npcVoiceLines, playerMessage, sceneMessages, turnMessages,
  type ChatMessage,
} from "../../frontend/lib/dialogue-history.ts";
import type { GameTurnResponse } from "../../frontend/lib/game-api.ts";

const record = (overrides: Partial<ChatMessage> = {}): ChatMessage => ({
  id: "old", speaker: "維達利亞", text: "泉水近來有異動。", kind: "npc",
  npcId: "vidalia", targetId: "vidalia", sceneId: "minglin", ...overrides,
});
function response(sceneId: string, dialogue: GameTurnResponse["story"]["dialogue"]): GameTurnResponse {
  return { turn_number: 8, state: { current_scene_id: sceneId }, story: { dialogue } } as GameTurnResponse;
}
const narrator = { speaker_type: "narrator" as const, speaker_id: null, speaker_name: "旁白", text: "你沿路走到泉眼。", emotion: null };

test("legacy Andre greeting is repaired by its speaker name, never assigned to Vidalia", () => {
  for (const npcId of [undefined, "vidalia"] as const) {
    const messages = migrateDialogueOwnership([record({ speaker: "安德烈", npcId })]);
    assert.equal(conversationMessages(messages, "minglin", "vidalia").length, 0);
    assert.equal(conversationMessages(messages, "minglin", "andre")[0].speaker, "安德烈");
    assert.equal(lastReplyVoiceLines(messages)[0].npcId, "andre");
  }
});

test("legacy narrator and its player action are scene messages without an NPC portrait/voice owner", () => {
  const original = [record({ kind: "player", speaker: "你", text: "調查泉眼" }), record({ speaker: "旁白" })];
  const before = JSON.stringify(original);
  const messages = migrateDialogueOwnership(original);
  assert.equal(conversationMessages(messages, "minglin", "vidalia").length, 0);
  assert.equal(sceneMessages(messages, "minglin").length, 2);
  assert.equal(messages[1].kind, "narrator");
  assert.equal(messages[1].npcId, undefined);
  assert.deepEqual(npcVoiceLines(messages), []);
  assert.equal(JSON.stringify(original), before);
});

test("unambiguous legacy player/reply pairs follow the named speaker", () => {
  const messages = migrateDialogueOwnership([
    record({ kind: "player", speaker: "你", text: "你好" }),
    record({ speaker: "安德烈" }),
  ]);
  assert.equal(conversationMessages(messages, "minglin", "andre").length, 2);
  assert.equal(conversationMessages(messages, "minglin", "vidalia").length, 0);
});

test("ambiguous records and missing scene metadata are preserved but not guessed into current history", () => {
  const messages = migrateDialogueOwnership([
    record({ speaker: "不明聲音", text: "原文應保留" }),
    record({ sceneId: undefined, speaker: "安德烈" }),
    record({ kind: "player", speaker: "你", text: "沒有對應回覆的舊輸入" }),
  ]);
  assert.equal(messages.length, 3);
  assert.equal(messages[0].text, "原文應保留");
  assert.equal(messages[1].sceneId, undefined);
  assert.equal(conversationMessages(messages, "minglin", "vidalia").length, 0);
  assert.equal(conversationMessages(messages, "minglin", "andre").length, 0);
  assert.deepEqual(sceneMessages(messages, "minglin"), []);
});

test("same NPC in different scenes keeps separate history and replay", () => {
  const messages = [
    record({ text: "議會庭的對話", turnNumber: 1 }),
    record({ sceneId: "minglin_life_spring", text: "泉眼旁的對話", turnNumber: 2 }),
    record({ speaker: "安德烈", npcId: "andre", targetId: "andre", text: "安德烈的對話", turnNumber: 3 }),
  ];
  assert.deepEqual(lastReplyVoiceLines(conversationMessages(messages, "minglin", "vidalia")), [{ npcId: "vidalia", text: "議會庭的對話" }]);
  assert.deepEqual(lastReplyVoiceLines(conversationMessages(messages, "minglin_life_spring", "vidalia")), [{ npcId: "vidalia", text: "泉眼旁的對話" }]);
  assert.deepEqual(lastReplyVoiceLines(conversationMessages(messages, "minglin", "andre")), [{ npcId: "andre", text: "安德烈的對話" }]);
});

test("movement narration belongs to the committed destination, not the NPC who was open", () => {
  const player = playerMessage("action", "前往命脈之泉", "minglin", "vidalia", "movement");
  const messages = turnMessages(response("minglin_life_spring", [narrator]), player, () => "reply");
  assert.equal(conversationMessages(messages, "minglin", "vidalia").length, 0);
  assert.equal(conversationMessages(messages, "minglin_life_spring", "vidalia").length, 0);
  assert.equal(sceneMessages(messages, "minglin_life_spring").length, 2);
  assert.deepEqual(npcVoiceLines(messages), []);
});

test("mixed NPC replies and narration retain individual speakers and replay only the current NPC", () => {
  const messages = turnMessages(response("minglin", [
    { speaker_type: "npc", speaker_id: "andre", speaker_name: "安德烈", text: "她在前方。", emotion: null },
    narrator,
    { speaker_type: "npc", speaker_id: "vidalia", speaker_name: "維達利亞", text: "請說。", emotion: null },
  ]), playerMessage("player", "我來調查", "minglin", "andre", "dialogue"), () => "reply");
  assert.equal(conversationMessages(messages, "minglin", "andre").length, 2);
  assert.deepEqual(lastReplyVoiceLines(conversationMessages(messages, "minglin", "vidalia")), [{ npcId: "vidalia", text: "請說。" }]);
  assert.equal(sceneMessages(messages, "minglin")[0].speaker, "旁白");
});

test("Alan and Veta keep their own voices in scene encounters instead of falling back to Vidalia", () => {
  const messages = turnMessages(response("veta_source", [
    { speaker_type: "npc", speaker_id: "veta", speaker_name: "維塔", text: "你想問什麼？", emotion: null },
    { speaker_type: "npc", speaker_id: null, speaker_name: "艾倫・沃克", text: "連線正常。", emotion: null },
  ]), playerMessage("player", "你是誰？", "veta_source", "veta", "dialogue"), () => "reply");
  assert.deepEqual(npcVoiceLines(messages).map(line => line.npcId), ["veta", "alan"]);
  assert.equal(sceneMessages(messages, "veta_source").length, 3);
  assert.equal(conversationMessages(messages, "veta_source", "vidalia").length, 0);
});

test("multi-line replies replay together and exclude older turns", () => {
  assert.deepEqual(lastReplyVoiceLines([
    record({ turnNumber: 1, text: "舊回覆" }), record({ turnNumber: 2, text: "第一句" }), record({ turnNumber: 2, text: "第二句" }),
  ]).map(line => line.text), ["第一句", "第二句"]);
});

test("migration keeps a byte-for-byte backup and never overwrites that original backup", () => {
  const values = new Map<string, string>();
  const storage = { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => { values.set(key, value); } };
  const original = JSON.stringify({ format_version: 3, messages: [record({ speaker: "旁白" })] });
  backupLegacyConversation(storage, "conversation", original);
  backupLegacyConversation(storage, "conversation", "later content");
  assert.equal(values.get("conversation:before-v4"), original);
});
