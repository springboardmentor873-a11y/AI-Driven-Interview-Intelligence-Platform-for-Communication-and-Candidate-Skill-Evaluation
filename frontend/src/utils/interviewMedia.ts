
let interviewMediaStream: MediaStream | null = null;

export const setInterviewMediaStream = (stream: MediaStream) => {
  interviewMediaStream = stream;
};

export const getInterviewMediaStream = () => {
  return interviewMediaStream;
};

export const clearInterviewMediaStream = () => {
  if (interviewMediaStream) {
    interviewMediaStream.getTracks().forEach((track) => {
      track.stop();
    });

    interviewMediaStream = null;
  }
};
