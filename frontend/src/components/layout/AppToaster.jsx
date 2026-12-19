import { Toaster, ToastBar, toast } from "react-hot-toast";
import { X } from "lucide-react";

export default function AppToaster() {
  return (
    <Toaster
      position="bottom-right"
      containerStyle={{ bottom: 24, right: 24, zIndex: 9999 }}
      toastOptions={{
        duration: 3500,
        className: "q-toast",
        style: {
          background: "var(--bg-surface)",
          color: "var(--text-primary)",
          border: "1px solid var(--border-default)",
          borderRadius: "12px",
          boxShadow: "0 16px 36px -6px rgba(0, 0, 0, 0.45), 0 0 0 1px var(--border-default)",
          fontFamily: "var(--font-sans)",
          fontSize: "14px",
          fontWeight: 500,
          padding: "11px 15px",
          maxWidth: "420px",
          backdropFilter: "blur(16px)",
          WebkitBackdropFilter: "blur(16px)",
        },
        success: { className: "q-toast q-toast-success", iconTheme: { primary: "var(--color-success)", secondary: "var(--bg-surface)" } },
        error: { className: "q-toast q-toast-error", iconTheme: { primary: "var(--color-danger)", secondary: "var(--bg-surface)" } },
        loading: { className: "q-toast q-toast-loading", iconTheme: { primary: "var(--color-accent)", secondary: "var(--bg-surface)" } },
      }}
    >
      {(toastItem) => (
        <ToastBar
          toast={toastItem}
          style={{
            ...toastItem.style,
            animation: toastItem.visible ? "q-toast-enter 220ms var(--ease) forwards" : "q-toast-exit 180ms var(--ease) forwards",
          }}
        >
          {({ icon, message }) => (
            <>
              {icon}
              <div className="q-toast-message">{message}</div>
              {toastItem.type !== "loading" && (
                <button onClick={() => toast.dismiss(toastItem.id)} className="q-toast-close" aria-label="Close notification">
                  <X size={14} />
                </button>
              )}
            </>
          )}
        </ToastBar>
      )}
    </Toaster>
  );
}
