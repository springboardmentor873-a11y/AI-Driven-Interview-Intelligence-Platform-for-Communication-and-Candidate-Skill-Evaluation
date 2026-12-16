import '@testing-library/jest-dom'

// jsdom lacks matchMedia; components and Framer Motion feature-detect it (reduced motion, pointer type).
if (!window.matchMedia) {
  window.matchMedia = (query) => ({
    matches: false, media: query, onchange: null,
    addListener: () => {}, removeListener: () => {},
    addEventListener: () => {}, removeEventListener: () => {}, dispatchEvent: () => false,
  })
}
