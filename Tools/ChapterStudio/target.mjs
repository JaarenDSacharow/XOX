export const project = 'xox-chapter-studio-8f27';
export const appId = '1:436699486985:web:95e9fc48e3806addd6d1d8';
export function guard(id, config) {
  if (id !== project || config.hosting?.public !== 'dist' ||
      config.hosting.site !== project || config.hosting.target ||
      config.firestore?.rules !== 'firestore.rules' ||
      config.firestore?.indexes !== 'firestore.indexes.json')
    throw Error('Refusing a deployment outside the pinned XOX workspace.');
}
