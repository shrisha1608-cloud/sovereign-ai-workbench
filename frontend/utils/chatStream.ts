import { apiFetch, readJson } from '@/utils/session';

export type ChatEvent = { type: string; [key: string]: any };

/** Sends a question and calls onEvent for each server-sent event. */
export async function streamAnswer(body: object, onEvent: (event: ChatEvent) => void, signal: AbortSignal) {
  const res = await apiFetch('/api/chat/stream', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal
  });
  if (!res.ok || !res.body) { await readJson(res); return; }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finished = false;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop()!;
    for (const part of parts) {
      if (!part.startsWith('data: ')) continue;
      const event = JSON.parse(part.slice(6));
      finished = finished || event.type === 'done' || event.type === 'error';
      onEvent(event);
    }
  }
  if (!finished) throw new Error('The connection was lost before the answer was complete.');
}
