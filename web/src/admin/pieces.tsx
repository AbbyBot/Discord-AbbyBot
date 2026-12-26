import { useEffect, useId, useRef, useState } from "react";

import { useCopy } from "./copy";

const TYPING = 300; // milliseconds without typing before searching

interface SearchFieldProps {
  label: string;
  initial?: string;
  onSearch: (text: string) => void;
}

export function SearchField({ label, initial = "", onSearch }: SearchFieldProps) {
  const id = useId();
  const [typed, setTyped] = useState(initial);
  const asked = useRef(initial);

  useEffect(() => {
    if (typed === asked.current) return;
    const timer = setTimeout(() => {
      asked.current = typed;
      onSearch(typed);
    }, TYPING);
    return () => clearTimeout(timer);
  }, [typed, onSearch]);

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="search"
        maxLength={100}
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
      />
    </div>
  );
}

interface PagerProps {
  page: number;
  total: number;
  pageSize: number;
  onPage: (page: number) => void;
}

export function Pager({ page, total, pageSize, onPage }: PagerProps) {
  const c = useCopy();
  if (total <= pageSize) return null;
  return (
    <div className="actions">
      <button type="button" className="button" disabled={page === 0} onClick={() => onPage(page - 1)}>
        {c.previous}
      </button>
      <button
        type="button"
        className="button"
        disabled={(page + 1) * pageSize >= total}
        onClick={() => onPage(page + 1)}
      >
        {c.next}
      </button>
    </div>
  );
}
