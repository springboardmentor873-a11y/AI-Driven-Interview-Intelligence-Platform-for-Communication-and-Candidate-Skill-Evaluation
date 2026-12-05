import api from "./api";

export interface EmotionAnalysisResponse {
  face_detected: boolean;
  dominant_expression: string | null;
  expression_scores: Record<string, number>;
}

export const analyzeEmotionFrame = async (
  imageBlob: Blob
): Promise<EmotionAnalysisResponse> => {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    throw new Error("Authentication required. Please log in again.");
  }

  const formData = new FormData();

  formData.append("image", imageBlob, "camera-frame.jpg");

  const response = await api.post<EmotionAnalysisResponse>(
    "/api/emotion/analyze-frame",
    formData,
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
};
