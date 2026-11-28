import { useCallback } from "react";
import AsyncState from "./AsyncState";
import { useApiData } from "../hooks/useApiData";
import { api } from "../services/api";
import { ApiError } from "../services/http";
import { LoadError } from "../services/unwrap";

export default function CertificatePreview({ filename }) {
  const load = useCallback(async (signal) => {
    let file;
    try {
      file = await api.downloadCertificate(filename, signal);
    } catch (error) {
      if (error instanceof ApiError) throw new LoadError(error.message);
      throw error;
    }
    if (!file) throw new LoadError("Certificate unavailable.");
    if (filename.endsWith(".txt")) {
      return { text: file.size <= 16 * 1024 ? await file.text() : null };
    }
    const image = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
    return { image };
  }, [filename]);
  const { data, isLoading, error, reload } = useApiData(load, { errorMessage: "Unable to load the certificate preview." });

  return (
    <section aria-label="Certificate preview" className="certificate-preview">
      <AsyncState isLoading={isLoading} error={error} onRetry={reload} loadingText="Loading certificate preview...">
        {data?.image ? <img src={data.image} alt="Generated blood donation certificate" />
          : data?.text ? <pre>{data.text}</pre> : <p>Download this certificate to read the text.</p>}
      </AsyncState>
    </section>
  );
}
