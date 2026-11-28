import { useEffect, useRef } from "react";

// Pop-up dialog used for errors such as "ticker not found".
export default function ErrorModal({ title = "Something went wrong", message, onClose }) {
  const buttonRef = useRef(null);

  useEffect(() => {
    if (!message) return undefined;
    buttonRef.current?.focus();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [message, onClose]);

  if (!message) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="error-modal-title"
        aria-describedby="error-modal-message"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-icon" aria-hidden="true">!</div>
        <h2 id="error-modal-title">{title}</h2>
        <p id="error-modal-message">{message}</p>
        <button ref={buttonRef} className="btn btn-primary" onClick={onClose}>
          OK
        </button>
      </div>
    </div>
  );
}
