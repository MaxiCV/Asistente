export default function Icon({ name }: { name: "search" | "arrow" | "close" | "book" | "chat" | "plus" | "send" | "filters" }) {
  const paths = {
    search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></>,
    arrow: <path d="M7 17 17 7M7 7h10v10" />,
    close: <path d="m6 6 12 12M18 6 6 18" />,
    book: <path d="M12 5v15M12 5C8 2 4 3 2 4v15c3-1 6-1 10 1 4-2 7-2 10-1V4c-2-1-6-2-10 1Z" />,
    chat: <><path d="M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 3V6a2 2 0 0 1 2-2Z" /><path d="M7 9h10M7 13h7" /></>,
    plus: <path d="M12 5v14M5 12h14" />,
    send: <path d="M5 12h14m-6-6 6 6-6 6" />,
    filters: <path d="M4 7h16M4 17h16M8 4v6m8 4v6" />,
  };
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]}</svg>;
}
