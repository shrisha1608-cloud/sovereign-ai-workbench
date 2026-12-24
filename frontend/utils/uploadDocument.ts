import { apiFetch, readJson } from '@/utils/session';

export type UploadedDocument = {
  id: string;
  filename: string;
  size_bytes: number;
  department: string;
  security_classification: string;
  chunk_count: number;
  status: string;
  error: string | null;
};

/** Hands a file to the server, which then indexes it in the background. */
export async function uploadDocument(file: File, classification = 'CONFIDENTIAL'): Promise<UploadedDocument> {
  if (file.size > 90 * 1024 * 1024) throw new Error('The file is too large to upload.');
  const formData = new FormData();
  formData.append('file', file);
  formData.append('security_classification', classification);
  return readJson(await apiFetch('/api/documents/upload', { method: 'POST', body: formData }));
}

/** Resolves when the document can be searched. Rejects with the reason if it cannot be indexed. */
export async function waitUntilIndexed(id: string): Promise<UploadedDocument> {
  while (true) {
    const doc = await readJson(await apiFetch(`/api/documents/${id}/status`));
    if (doc.status === 'INDEXED') return doc;
    if (doc.status === 'FAILED') throw new Error(doc.error ?? 'The document could not be indexed.');
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}
