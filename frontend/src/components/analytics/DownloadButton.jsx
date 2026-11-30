import { useState } from "react";
import Button from "../ui/Button";
import { downloadErrorMessage } from "../../utils/download";
import { downloadFile } from "../../utils/downloadFile";

/** A button that downloads a report from the API. It shows "Preparing…" while it works and says so if it fails. */
export default function DownloadButton({ path, params, fallbackName, children, variant = "ghost", className = "!px-5 !py-2 text-sm" }) {
  const [state, setState] = useState({ busy: false, message: "" });

  const run = async () => {
    setState({ busy: true, message: "" });
    try {
      await downloadFile(path, { params, fallbackName });
      setState({ busy: false, message: "" });
    } catch (error) {
      setState({ busy: false, message: await downloadErrorMessage(error) });
    }
  };

  return (
    <span className="inline-flex flex-col items-start gap-1">
      <Button type="button" variant={variant} className={className} disabled={state.busy} onClick={run}>
        {state.busy ? "Preparing…" : children}
      </Button>
      <span role="alert" className="max-w-xs text-xs text-red-300">{state.message}</span>
    </span>
  );
}
