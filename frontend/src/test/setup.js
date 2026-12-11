import "@testing-library/jest-dom/vitest";

if (typeof HTMLCanvasElement !== "undefined") {
  HTMLCanvasElement.prototype.getContext = function getContextMock(type) {
    if (type !== "2d") return null;
    const width = this.width || 320;
    const height = this.height || 240;
    return {
      clearRect: () => {},
      fillRect: () => {},
      drawImage: () => {},
      getImageData: () => ({
        data: new Uint8ClampedArray(width * height * 4),
      }),
      fillStyle: "#4f46e5",
    };
  };
}
