import type { CharacterVoiceId } from "./character-voice";
import type { GameTurnResponse, PlayerChoice } from "./game-api";

export type DialogueNpcId = Exclude<CharacterVoiceId, "narrator">;
export type ChatMessage = {
  id: string;
  speaker: string;
  text: string;
  kind: "npc" | "player" | "narrator" | "unattributed";
  npcId?: DialogueNpcId;
  targetId?: DialogueNpcId | "landmark";
  sceneId?: string;
  turnNumber?: number;
  emotion?: string | null;
};

// Legacy records have display names but may have an incorrectly inferred NPC ID.
const npcNames: Record<string, DialogueNpcId> = {
  維達利亞: "vidalia", 安德烈: "andre", 門梅司文托: "menmesvento",
  達索: "dasso", 塞特: "seth", 希拉: "syra",
  艾倫: "alan", "艾倫・沃克": "alan", 維塔: "veta",
};
const npcIds = new Set<string>(Object.values(npcNames));

export function isDialogueNpcId(value: unknown): value is DialogueNpcId {
  return typeof value === "string" && npcIds.has(value);
}

export function isChatMessage(value: unknown): value is ChatMessage {
  if (!value || typeof value !== "object") return false;
  const message = value as ChatMessage;
  return typeof message.id === "string" && typeof message.speaker === "string"
    && typeof message.text === "string"
    && ["npc", "player", "narrator", "unattributed"].includes(message.kind);
}

export function migrateDialogueOwnership(messages: ChatMessage[]): ChatMessage[] {
  const normalized = messages.map((message): ChatMessage => {
    if (message.kind === "player") return { ...message };
    if (message.speaker === "旁白" || message.kind === "narrator") {
      return { ...message, kind: "narrator", npcId: undefined, targetId: "landmark" };
    }
    const npcId = npcNames[message.speaker];
    if (npcId) return { ...message, kind: "npc", npcId, targetId: npcId };
    // Retain ambiguous records, but never guess an owner from the currently open panel.
    return { ...message, kind: "unattributed", npcId: undefined, targetId: undefined };
  });
  return normalized.map((message, index) => {
    if (message.kind !== "player") return message;
    const replies: ChatMessage[] = [];
    for (let i = index + 1; i < normalized.length && normalized[i].kind !== "player"; i++) {
      replies.push(normalized[i]);
    }
    const speakers = new Set(replies.filter(reply => reply.kind === "npc").map(reply => reply.npcId));
    if (replies.length && replies.every(reply => reply.sceneId === message.sceneId && reply.kind === "narrator")) {
      return { ...message, npcId: undefined, targetId: "landmark" as const };
    }
    if (speakers.size === 1 && replies.every(reply => reply.sceneId === message.sceneId && reply.kind === "npc")) {
      const npcId = [...speakers][0];
      return { ...message, npcId, targetId: npcId };
    }
    // Only an explicit, consistent target can disambiguate a multi-speaker exchange.
    if (isDialogueNpcId(message.npcId) && message.targetId === message.npcId && speakers.has(message.npcId)) return message;
    return { ...message, npcId: undefined, targetId: undefined };
  });
}

export function conversationMessages(messages: ChatMessage[], sceneId: string, npcId: DialogueNpcId): ChatMessage[] {
  return messages.filter(message => message.sceneId === sceneId && message.speaker !== "系統"
    && (message.kind === "npc" || message.kind === "player")
    && message.npcId === npcId && message.targetId === npcId);
}

export function sceneMessages(messages: ChatMessage[], sceneId: string): ChatMessage[] {
  return messages.filter(message => message.sceneId === sceneId && message.speaker !== "系統"
    && (message.kind === "narrator"
      || message.kind === "player" && message.targetId === "landmark"
      || (message.kind === "npc" || message.kind === "player") && (message.npcId === "veta" || message.npcId === "alan")));
}

export function playerMessage(
  id: string, text: string, sceneId: string, targetNpcId: string | null, actionMode: PlayerChoice["action_mode"],
): ChatMessage {
  const npcId = actionMode === "dialogue" && isDialogueNpcId(targetNpcId) ? targetNpcId : undefined;
  return { id, speaker: "你", text, kind: "player", npcId, targetId: npcId ?? "landmark", sceneId };
}

export function turnMessages(turn: GameTurnResponse, player: ChatMessage, makeId: () => string): ChatMessage[] {
  // Use the committed scene, not a requested destination or the previously open NPC.
  const scope = { sceneId: turn.state.current_scene_id, turnNumber: turn.turn_number };
  return [{ ...player, ...scope }, ...turn.story.dialogue.filter(line => line.speaker_name !== "系統").map((line): ChatMessage => {
    const base = { id: makeId(), speaker: line.speaker_name, text: line.text, emotion: line.emotion, ...scope };
    if (line.speaker_type === "narrator") return { ...base, kind: "narrator", targetId: "landmark" };
    const npcId = isDialogueNpcId(line.speaker_id) ? line.speaker_id : npcNames[line.speaker_name];
    return npcId ? { ...base, kind: "npc", npcId, targetId: npcId } : { ...base, kind: "unattributed" };
  })];
}

export function npcVoiceLines(messages: ChatMessage[]): Array<{ npcId: DialogueNpcId; text: string }> {
  return messages.flatMap(message => message.kind === "npc" && isDialogueNpcId(message.npcId) && message.text.trim()
    ? [{ npcId: message.npcId, text: message.text }] : []);
}

export function lastReplyVoiceLines(messages: ChatMessage[]): ReturnType<typeof npcVoiceLines> {
  const last = messages.findLast(message => message.kind === "npc" && isDialogueNpcId(message.npcId) && message.text.trim());
  if (!last) return [];
  return npcVoiceLines(last.turnNumber === undefined ? [last] : messages.filter(message => message.turnNumber === last.turnNumber));
}

export function backupLegacyConversation(storage: Pick<Storage, "getItem" | "setItem">, key: string, raw: string): void {
  const backupKey = `${key}:before-v4`;
  if (storage.getItem(backupKey) === null) storage.setItem(backupKey, raw);
}
