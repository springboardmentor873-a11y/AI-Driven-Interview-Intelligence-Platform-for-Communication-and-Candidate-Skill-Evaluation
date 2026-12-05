
import api from "./api";

export interface SpeechTranscriptionResponse {
  transcript: string;
}

export const transcribeAudio = async (
  audioBlob: Blob
): Promise<SpeechTranscriptionResponse> => {
  const formData = new FormData();

  const extension = audioBlob.type.includes("mp4")
    ? "mp4"
    : audioBlob.type.includes("ogg")
      ? "ogg"
      : audioBlob.type.includes("wav")
        ? "wav"
        : "webm";

  formData.append(
    "audio",
    audioBlob,
    `recording.${extension}`
  );

  const token = sessionStorage.getItem("access_token");

  const response = await api.post<SpeechTranscriptionResponse>(
    "/api/speech/transcribe",
    formData,
    {
     headers: {
  Authorization: `Bearer ${token}`,
  "Content-Type": "multipart/form-data",
},
    }
  );

  return response.data;
};
