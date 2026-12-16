// Used by Jest only. Vite builds with esbuild and does not read this file.
module.exports = {
  presets: [['@babel/preset-env', { targets: { node: 'current' } }], ['@babel/preset-react', { runtime: 'automatic' }]],
  plugins: ['babel-plugin-transform-vite-meta-env'],
}
