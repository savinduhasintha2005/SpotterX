import { copyFileSync, cpSync, mkdirSync, rmSync, symlinkSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const sharedApp = new URL('../.shared', import.meta.url);
const appSource = new URL('../../frontend/src/app', import.meta.url);
const publicAssets = new URL('../../frontend/public/assets/', import.meta.url);
const adminBrand = new URL('../src/brand/', import.meta.url);
const adminAssets = new URL('../.assets/', import.meta.url);
const loginImage = new URL('../../frontend/src/assets/images/gym.jpg', import.meta.url);
const bannerImage = new URL('../../frontend/src/assets/images/dashboard-hero.jpg', import.meta.url);

// Keep shared imports inside this Angular workspace so they use its dependencies.
rmSync(sharedApp, { force: true });
symlinkSync(fileURLToPath(appSource), sharedApp, 'junction');

rmSync(adminAssets, { recursive: true, force: true });
mkdirSync(new URL('images/', adminAssets), { recursive: true });

for (const directory of ['brand', 'fonts', 'icons', 'illustrations']) {
  cpSync(new URL(directory, publicAssets), new URL(directory, adminAssets), { recursive: true });
}
cpSync(adminBrand, new URL('brand', adminAssets), { recursive: true });
copyFileSync(loginImage, new URL('images/gym.jpg', adminAssets));
copyFileSync(bannerImage, new URL('images/dashboard-hero.jpg', adminAssets));
