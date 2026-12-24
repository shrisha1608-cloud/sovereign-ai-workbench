import { useCallback, useEffect, useState } from 'react';
import { apiFetch, readJson } from '@/utils/session';

export type ApiState<T> = { data: T | null; error: string; loading: boolean; reload: () => void };

/** Loads JSON from the backend. Pass null to load nothing yet. */
export function useApi<T = any>(path: string | null): ApiState<T> {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string }>({ path: null, data: null, error: '' });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!path) return;
    let ignore = false;
    apiFetch(path).then(readJson)
      .then((data) => { if (!ignore) setState({ path, data, error: '' }); })
      .catch((err) => { if (!ignore) setState({ path, data: null, error: err.message }); });
    return () => { ignore = true; };
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const current = state.path === path;
  return { data: current ? state.data : null, error: current ? state.error : '', loading: !!path && !current, reload };
}
