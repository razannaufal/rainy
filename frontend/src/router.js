import { createRouter, createWebHashHistory } from 'vue-router'
import MascotWindowView from './views/MascotWindowView.vue'
import OverlayPillView from './views/OverlayPillView.vue'
import PanelWindowView from './views/PanelWindowView.vue'

const routes = [
  {
    path: '/',
    redirect: '/panel',
  },
  {
    path: '/mascot',
    name: 'mascot',
    component: MascotWindowView,
  },
  {
    path: '/panel',
    name: 'panel',
    component: PanelWindowView,
  },
  {
    path: '/overlay',
    name: 'overlay',
    component: OverlayPillView,
  },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

export default router
