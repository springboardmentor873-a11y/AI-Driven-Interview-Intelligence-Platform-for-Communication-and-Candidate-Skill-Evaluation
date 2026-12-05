
import api from "./api";

export interface RecordingUploadResponse {
  message: string;
  recording_id: number;
  session_id: number;
}

function getExtension(blob: Blob): string {
  if (blob.type.includes("mp4")) return "mp4";
  if (blob.type.includes("ogg")) return "ogg";
  if (blob.type.includes("wav")) return "wav";
  return "webm";
}

export async function uploadInterviewRecordings(
  sessionId: number,
  videoBlob: Blob,
  audioBlob: Blob
): Promise<RecordingUploadResponse> {
  const formData = new FormData();

  formData.append(
    "video_file",
    videoBlob,
    `interview-video.${getExtension(videoBlob)}`
  );

  formData.append(
    "audio_file",
    audioBlob,
    `interview-audio.${getExtension(audioBlob)}`
  );

  const token = sessionStorage.getItem("access_token");

  const response = await api.post<RecordingUploadResponse>(
    `/api/recordings/${sessionId}/upload`,
    formData,
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
}
