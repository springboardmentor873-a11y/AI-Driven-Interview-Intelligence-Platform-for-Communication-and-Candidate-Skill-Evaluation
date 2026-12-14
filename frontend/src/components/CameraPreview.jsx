import { useEffect, useRef } from 'react'

// A small mirrored live preview of a camera stream. Video is never recorded or sent anywhere -
// this element only shows what the camera sees right now.
export default function CameraPreview({ stream, className = '', videoRef }) {
  const localVideoRef = useRef(null)
  const ref = videoRef ?? localVideoRef

  useEffect(() => {
    const video = ref.current
    if (!video) return undefined
    video.srcObject = stream
    return () => {
      video.srcObject = null
    }
  }, [ref, stream])

  if (!stream) return null

  return (
    <video
      ref={ref}
      autoPlay
      muted
      playsInline
      className={`aspect-video w-full scale-x-[-1] rounded-2xl bg-ink object-cover ${className}`}
    />
  )
}
