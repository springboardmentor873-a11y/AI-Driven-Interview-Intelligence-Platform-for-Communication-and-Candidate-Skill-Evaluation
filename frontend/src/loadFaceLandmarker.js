import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision'
import simdLoader from '@mediapipe/tasks-vision/vision_wasm_internal.js?url'
import simdBinary from '@mediapipe/tasks-vision/vision_wasm_internal.wasm?url'
import scalarLoader from '@mediapipe/tasks-vision/vision_wasm_nosimd_internal.js?url'
import scalarBinary from '@mediapipe/tasks-vision/vision_wasm_nosimd_internal.wasm?url'

export async function loadFaceLandmarker() {
  const supportsSimd = await FilesetResolver.isSimdSupported()
  return FaceLandmarker.createFromOptions(
    {
      wasmLoaderPath: supportsSimd ? simdLoader : scalarLoader,
      wasmBinaryPath: supportsSimd ? simdBinary : scalarBinary,
    },
    {
      baseOptions: { modelAssetPath: `${import.meta.env.BASE_URL}models/face_landmarker.task` },
      runningMode: 'VIDEO',
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    },
  )
}
