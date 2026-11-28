import { useEffect, useRef, useState } from "react";

export function useNavigationDisclosure() {
  const [open, setOpen] = useState(false);
  const trigger = useRef(null);
  const navigation = useRef(null);

  useEffect(() => {
    if (open) navigation.current?.querySelector("a[href]")?.focus();
  }, [open]);

  function handleEscape(event) {
    if (event.key !== "Escape" || !open) return;
    event.preventDefault();
    setOpen(false);
    trigger.current?.focus();
  }

  return { open, toggle: () => setOpen(value => !value), close: () => setOpen(false), trigger, navigation, handleEscape };
}
