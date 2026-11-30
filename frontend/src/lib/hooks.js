import { useCallback, useEffect, useState } from "react";
import { api, withQuery } from "./api.js";

/** Subjects already uploaded for a board, for suggestions and pickers. */
export function useSubjects(board, refreshKey = 0) {
  const [subjects, setSubjects] = useState([]);
  useEffect(() => {
    let active = true;
    api(withQuery("/subjects", { board }))
      .then((data) => active && setSubjects(data.subjects))
      .catch(() => active && setSubjects([]));
    return () => {
      active = false;
    };
  }, [board, refreshKey]);
  return subjects;
}

/** Loads data with `loader()` and exposes { data, error, loading, reload }. */
export function useLoad(loader, deps) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(loader, deps);
  const reload = useCallback(() => {
    setState((current) => ({ ...current, loading: true, error: "" }));
    return load()
      .then((data) => setState({ data, error: "", loading: false }))
      .catch((error) => setState({ data: null, error: error.message, loading: false }));
  }, [load]);
  useEffect(() => {
    reload();
  }, [reload]);
  return { ...state, reload };
}
