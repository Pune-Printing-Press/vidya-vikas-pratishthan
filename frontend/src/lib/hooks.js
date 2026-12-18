import { useCallback, useEffect, useState } from "react";
import { api, withQuery } from "./api.js";
import { DEFAULT_GRADE, GRADES } from "./constants.js";

/** The standard being worked on, remembered between pages and visits. */
export function useGrade() {
  const [grade, setGrade] = useState(() => {
    const saved = Number(window.localStorage.getItem("grade"));
    return GRADES.includes(saved) ? saved : DEFAULT_GRADE;
  });
  const choose = useCallback((value) => {
    const number = Number(value);
    window.localStorage.setItem("grade", String(number));
    setGrade(number);
  }, []);
  return [grade, choose];
}

/** Subjects already uploaded for a board and standard, for suggestions and pickers. */
export function useSubjects(board, grade = DEFAULT_GRADE, refreshKey = 0) {
  const [subjects, setSubjects] = useState([]);
  useEffect(() => {
    let active = true;
    api(withQuery("/subjects", { board, grade }))
      .then((data) => active && setSubjects(data.subjects))
      .catch(() => active && setSubjects([]));
    return () => {
      active = false;
    };
  }, [board, grade, refreshKey]);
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
