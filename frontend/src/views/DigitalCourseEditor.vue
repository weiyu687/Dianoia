<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ChevronLeft, ChevronRight, Download, Film, Headphones, Mic, Save, Sparkles, Trash2, UserRound } from 'lucide-vue-next'
import { api } from '../api'
import Modal from '../components/Modal.vue'
import '../digitalCourses.css'

const workspace = '/digital-courses'
const router = useRouter()
const path = workspace + '/' + useRoute().params.id
const project = ref(null)
const assets = ref([])
const folders = ref([])
const studioPresets = ref(null)
const studioLoading = ref(false)
const studioError = ref('')
const gestureClips = ref([])
const gestureForm = ref(null)
const motionForm = ref(null)
const motionError = ref('')
const gestureUploadError = ref('')
const gestureNotice = ref('')
const stage = ref(null)
let dragging = null
const materialKind = ref('avatar')
const materialSource = ref('official')
const index = ref(0)
const changed = ref(false)
const busy = ref(false)
const deleting = ref(false)
const error = ref('')
const pollError = ref('')
let timer
let disposed = false

const job = computed(() => project.value?.job)
const active = computed(() => ['queued', 'running'].includes(job.value?.status))
const locked = computed(() => active.value || busy.value)
const slide = computed(() => project.value?.slides[index.value])
const isComplete = computed(() => project.value?.slides.every((page) => page.script.trim()))
const anyScript = computed(() => project.value?.slides.some((page) => page.script.trim()))
const readable = (page) => Boolean(page?.text?.trim() || page?.notes?.trim())
const readablePages = computed(() => project.value?.slides.some(readable))
const missingPages = computed(() => project.value?.slides.some((page) => readable(page) && !page.script.trim()))
const chosenAvatar = computed(() => assets.value.find((asset) => asset.id === project.value?.avatar))
const studioAvailable = computed(() => !!project.value?.studio && !!studioPresets.value)
const editableLayers = computed(() => studioAvailable.value && studioPresets.value.editable_layers)
const gestureEnabled = computed(() => studioAvailable.value && studioPresets.value.gestures)
const motionPresets = computed(() => Object.entries(studioPresets.value?.motion_presets || {}))
const availableGestures = computed(() => gestureClips.value.filter((clip) => clip.avatar_id === project.value?.avatar))
const sentences = computed(() => (slide.value?.script || '').split(/(?<=[。！？；!?;])|(?<=\.)(?=\s|$)|\n+/)
  .map((line) => line.trim()).filter(Boolean))
const selectedTheme = computed(() => studioPresets.value?.themes[project.value?.studio?.theme])
const pageScene = computed(() => project.value?.studio?.pages[index.value] || 'auto')
function sceneKey(i) {
  const studio = project.value.studio
  if (!studio) return 'studio'
  const override = studio.pages[i]
  if (override && override !== 'auto') return override
  if (studio.layout !== 'auto') return studio.layout
  return i === 0 || i === project.value.page_count - 1 ? 'studio' : 'focus'
}
const scene = computed(() => studioAvailable.value ? studioPresets.value.layouts[sceneKey(index.value)] : null)
const pageNumber = computed(() => index.value + 1)
const currentGesture = computed(() => project.value?.studio?.gestures?.[pageNumber.value])
const gesturePreview = computed(() => availableGestures.value.find((clip) => clip.id === currentGesture.value?.gesture_id))
const halfBodyClip = computed(() => Object.entries(project.value?.studio?.gestures || {})
  .filter(([page]) => sceneKey(Number(page) - 1) !== 'focus')
  .map(([, cue]) => availableGestures.value.find((clip) => clip.id === cue.gesture_id))
  .find((clip) => clip?.half_body))
const presenterImage = computed(() => halfBodyClip.value
  ? '/api' + workspace + '/gestures/' + halfBodyClip.value.id + '/reference'
  : preview(chosenAvatar.value?.id))
const background = computed(() => project.value?.studio?.background)
const animation = computed(() => project.value?.studio?.animations?.[pageNumber.value])
const animationCue = computed(() => project.value?.studio?.animation_cues?.[pageNumber.value] ?? 0)
const CANVAS_WIDTH = 1920
const CANVAS_HEIGHT = 1080
const presenterRect = computed(() => {
  if (!scene.value?.avatar) return null
  const [x, y, width, height] = scene.value.avatar
  return project.value.studio.presenter?.[pageNumber.value] ?? { x, y, width, height }
})
const hasPageGesture = computed(() => Boolean(presenterRect.value && currentGesture.value))
const hasPresenterScenes = computed(() => project.value?.slides.some((_, i) => sceneKey(i) !== 'focus'))
const sceneStyle = computed(() => {
  const theme = selectedTheme.value
  if (!theme) return {}
  return {
    '--stage-top': theme.top, '--stage-bottom': theme.bottom,
    '--stage-ink': theme.ink, '--stage-accent': theme.accent,
    '--stage-frame': theme.frame, '--stage-matte': theme.matte,
  }
})
function placement(bounds) {
  const [x, y, width, height] = bounds
  return { left: `${x / 19.2}%`, top: `${y / 10.8}%`, width: `${width / 19.2}%`, height: `${height / 10.8}%` }
}
function chooseScene(value) {
  project.value.studio.pages = Array.from({ length: project.value.page_count }, (_, i) =>
    i === index.value ? value : project.value.studio.pages[i] || 'auto')
  changed.value = true
}
const options = computed(() => {
  const grouped = new Set(folders.value.flatMap((folder) => folder.samples.map((sample) => sample.id)))
  return [
    ...assets.value.filter((asset) => !grouped.has(asset.id) || asset.id === project.value?.voice),
    ...folders.value.map((folder) => ({
      id: 'folder-' + folder.id, kind: 'voice', name: folder.name, preset: false, count: folder.samples.length,
      previewId: folder.reference_id, unavailable: !folder.reference_id,
    })),
  ]
})
const chosenVoice = computed(() => options.value.find((asset) => asset.id === project.value?.voice && !asset.unavailable))
const visibleMaterials = computed(() => options.value.filter((asset) => asset.kind === materialKind.value &&
  asset.preset === (materialSource.value === 'official')))
const video = '/api' + path + '/video'
const audio = '/api' + path + '/audio'
const videoPreview = '/api' + path + '/preview-video'
const preview = (id) => '/api' + workspace + '/assets/' + id + '/preview'
const slideImage = (i) => '/api' + path + '/pages/' + (i + 1)
const layerPath = (layer) => path + '/studio/layers/' + layer
const layerSource = (layer, asset) => '/api' + layerPath(layer) + '?v=' + asset.id

function setPresenter(changes) {
  if (!editableLayers.value || !presenterRect.value || locked.value) return
  const rect = { ...presenterRect.value, ...changes }
  project.value.studio.presenter ??= {}
  project.value.studio.presenter[pageNumber.value] = rect
  changed.value = true
}

function resetPresenter() {
  delete project.value.studio.presenter[pageNumber.value]
  changed.value = true
}

function beginDrag(event, resize = false) {
  if (!editableLayers.value || locked.value || !presenterRect.value || event.button !== 0) return
  if (!resize && event.target.closest('button')) return
  const bounds = stage.value.getBoundingClientRect()
  dragging = { id: event.pointerId, startX: event.clientX, startY: event.clientY, bounds, resize,
    page: pageNumber.value, rect: { ...presenterRect.value } }
  event.currentTarget.setPointerCapture(event.pointerId)
  event.preventDefault()
}

function moveDrag(event) {
  if (!dragging || dragging.id !== event.pointerId || dragging.page !== pageNumber.value) return
  const { startX, startY, bounds, rect, resize } = dragging
  const dx = Math.round((event.clientX - startX) * CANVAS_WIDTH / bounds.width / 2) * 2
  const dy = Math.round((event.clientY - startY) * CANVAS_HEIGHT / bounds.height / 2) * 2
  const clamp = (value, min, max) => Math.min(max, Math.max(min, value))
  if (resize) {
    setPresenter({ width: clamp(rect.width + dx, 120, CANVAS_WIDTH - rect.x),
      height: clamp(rect.height + dy, 120, CANVAS_HEIGHT - rect.y) })
  } else {
    setPresenter({ x: clamp(rect.x + dx, 0, CANVAS_WIDTH - rect.width),
      y: clamp(rect.y + dy, 0, CANVAS_HEIGHT - rect.height) })
  }
}

function endDrag(event) {
  if (dragging?.id === event.pointerId) dragging = null
}

function setAnimationCue(value) {
  project.value.studio.animation_cues ??= {}
  project.value.studio.animation_cues[pageNumber.value] = Number(value)
  changed.value = true
}

function setGesture(id, after = currentGesture.value?.after ?? 0, page = pageNumber.value) {
  project.value.studio.gestures ??= {}
  if (id) project.value.studio.gestures[page] = { gesture_id: id, after: Number(after) }
  else delete project.value.studio.gestures[page]
  changed.value = true
}

function scriptChanged() {
  if (currentGesture.value?.after > sentences.value.length) setGesture('')
  changed.value = true
}

function openGestureUpload() {
  gestureUploadError.value = ''
  gestureForm.value = { avatar: chosenAvatar.value.name }
}

async function suggestGesture() {
  if (locked.value) return
  const page = pageNumber.value
  busy.value = true
  error.value = ''
  gestureNotice.value = ''
  try {
    await save()
    const { cue } = await api(path + '/gesture-suggestion/' + page, { method: 'POST' })
    if (cue) {
      setGesture(cue.gesture_id, cue.after, page)
      gestureNotice.value = `已为第 ${page} 页推荐动作。请检查位置并保存。`
    } else {
      gestureNotice.value = '这页暂时没有合适的动作建议。'
    }
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}

async function addGesture(event) {
  if (locked.value || !chosenAvatar.value) return
  const form = new FormData(event.currentTarget)
  form.set('avatar_id', project.value.avatar)
  busy.value = true
  gestureUploadError.value = ''
  try {
    const clip = await api(workspace + '/gestures', { method: 'POST', body: form })
    gestureClips.value = [clip, ...gestureClips.value]
    gestureForm.value = null
  } catch (failure) {
    gestureUploadError.value = failure.message
  } finally {
    busy.value = false
  }
}

function openMotionForm() {
  const [pose, label] = motionPresets.value[0]
  motionError.value = ''
  motionForm.value = { pose, name: label }
}

function selectMotion(pose) {
  const labels = Object.fromEntries(motionPresets.value)
  if (motionForm.value.name === labels[motionForm.value.pose]) motionForm.value.name = labels[pose]
  motionForm.value.pose = pose
}

async function generateMotion() {
  if (locked.value || !motionForm.value) return
  busy.value = true
  motionError.value = ''
  gestureNotice.value = ''
  try {
    await save()
    receive(await api(path + '/gesture-jobs', {
      method: 'POST', body: { ...motionForm.value, revision: project.value.revision },
    }))
    motionForm.value = null
  } catch (failure) {
    motionError.value = failure.message
  } finally {
    busy.value = false
  }
}

async function deleteGesture(clip) {
  if (!clip || locked.value || !window.confirm(`删除动作「${clip.name}」？`)) return
  busy.value = true
  error.value = ''
  try {
    await save()
    await api(workspace + '/gestures/' + clip.id, { method: 'DELETE' })
    gestureClips.value = gestureClips.value.filter((item) => item.id !== clip.id)
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}

async function changeLayer(layer, file = null) {
  if (locked.value) return
  busy.value = true
  error.value = ''
  try {
    await save()
    const revision = project.value.revision
    if (file) {
      const body = new FormData()
      body.set('revision', String(revision))
      body.set('file', file)
      receive(await api(layerPath(layer), { method: 'PUT', body }))
    } else {
      receive(await api(layerPath(layer) + '?revision=' + revision, { method: 'DELETE' }))
    }
  } catch (failure) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}

function pickLayer(event, layer) {
  const file = event.target.files[0]
  event.target.value = ''
  if (file) changeLayer(layer, file)
}

function receive(value) {
  project.value = value
  if (value.studio && !studioPresets.value && !studioLoading.value && !studioError.value) loadStudio()
  clearTimeout(timer)
  if (active.value && !disposed) timer = setTimeout(refresh, 1800)
}

async function loadStudio() {
  if (studioLoading.value) return
  studioLoading.value = true
  studioError.value = ''
  try {
    const presets = await api(workspace + '/studio-presets')
    if (!disposed) {
      studioPresets.value = presets
      if (presets.gestures) gestureClips.value = await api(workspace + '/gestures')
    }
  } catch (failure) {
    if (!disposed) studioError.value = failure.status === 404
      ? '当前后端未提供分镜设置，请重启新版后端后再试。'
      : '暂时无法读取分镜设置，请重试。'
  } finally {
    studioLoading.value = false
  }
}

async function refresh() {
  try {
    const current = await api(path)
    if (disposed) return
    if (job.value?.kind === 'gesture' && active.value && current.job?.status === 'succeeded') {
      gestureClips.value = await api(workspace + '/gestures')
      if (disposed) return
      gestureNotice.value = '动作已生成。可查看原片，再选择插入位置。'
    }
    pollError.value = ''
    receive(current)
  } catch (failure) {
    if (disposed) return
    pollError.value = failure.message
    if (failure.status !== 401 && failure.status !== 404) timer = setTimeout(refresh, 4000)
  }
}

function leave(event) {
  if (changed.value) { event.preventDefault(); event.returnValue = '' }
}

onMounted(async () => {
  window.addEventListener('beforeunload', leave)
  try {
    const [data, catalog, voiceFolders] = await Promise.all([
      api(path), api(workspace + '/assets'), api(workspace + '/voice-folders'),
    ])
    if (disposed) return
    assets.value = catalog
    folders.value = voiceFolders
    receive(data)
  } catch (failure) { error.value = failure.message }
})
onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
  window.removeEventListener('beforeunload', leave)
})
onBeforeRouteLeave(() => !changed.value || window.confirm('还有未保存的修改，确定离开？'))

async function save() {
  if (!changed.value) return
  const { title, avatar, voice, revision, slides, studio } = project.value
  const value = await api(path, {
    method: 'PUT', body: { title, avatar, voice, revision, studio, scripts: slides.map((page) => page.script) },
  })
  changed.value = false
  receive(value)
}

function chooseMaterial(item) {
  if (locked.value || item.unavailable || project.value[item.kind] === item.id) return
  if (item.kind === 'avatar' && Object.keys(project.value.studio?.gestures || {}).length) {
    if (!window.confirm('更换形象会移除本项目已安排的讲师动作，动作素材仍保留。继续更换？')) return
    project.value.studio.gestures = {}
  }
  project.value[item.kind] = item.id
  changed.value = true
}

async function act(kind, scope) {
  if (locked.value) return
  if (kind === 'scripts' && scope === 'page' && slide.value.script.trim() && !window.confirm('用新稿件替换本页现有口播稿？')) return
  if (kind === 'scripts' && scope === 'all' && anyScript.value &&
      !window.confirm('为所有有可读内容的页面重新生成讲稿，并替换这些页面的现有稿件？')) return
  const page = scope === 'page' ? index.value + 1 : undefined
  busy.value = true
  error.value = ''
  try {
    await save()
    if (kind !== 'save') receive(await api(path + '/jobs', { method: 'POST',
      body: { kind, revision: project.value.revision, page, replace_existing: scope === 'all' } }))
  } catch (failure) { error.value = failure.message }
  finally { busy.value = false }
}

async function remove() {
  busy.value = true
  error.value = ''
  try {
    await api(path + '?revision=' + project.value.revision, { method: 'DELETE' })
    changed.value = false
    await router.push(workspace)
  } catch (failure) { error.value = failure.message; deleting.value = false }
  finally { busy.value = false }
}
</script>

<template>
  <div class="page digital-courses digital-editor">
    <RouterLink class="text-link back-link" :to="workspace"><ArrowLeft :size="16" /> 数字课程</RouterLink>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!project && !error" class="empty-state" role="status">正在加载项目</p>
    <template v-if="project">
      <header class="page-heading">
        <div class="digital-project-title"><input v-model="project.title" aria-label="项目名称" maxlength="160" :disabled="locked" @input="changed = true">
          <p>{{ project.filename }} · {{ project.page_count }} 页<span v-if="changed"> · 有未保存的修改</span></p></div>
        <div class="actions">
          <button class="button secondary" :disabled="locked || !readablePages" @click="act('scripts', 'all')"><Sparkles :size="16" /> 一键生成全部讲稿</button>
          <button class="button subtle icon-only danger-text" title="删除项目" aria-label="删除项目" :disabled="locked" @click="deleting = true"><Trash2 :size="16" /></button>
          <button class="button secondary" :disabled="locked || !changed" @click="act('save')"><Save :size="16" /> 保存</button>
          <button class="button primary" :disabled="locked || !isComplete || (hasPresenterScenes && !chosenAvatar) || !chosenVoice" @click="act('video')"><Film :size="17" /> 生产视频</button>
        </div>
      </header>
      <section v-if="job" class="panel digital-job" aria-label="生产进度">
        <div role="status"><strong>{{ job.stage }}</strong><small>{{ job.completed }} / {{ job.total }} 页</small></div>
        <progress :value="job.completed" :max="job.total" aria-label="已处理页面"></progress>
        <p v-if="job.error" class="error">{{ job.error }}</p>
        <p v-if="pollError" class="error">{{ pollError }} <button class="button subtle" @click="refresh">重新查询</button></p>
      </section>
      <div class="digital-workspace panel">
        <aside class="digital-pages" aria-label="课件页面">
          <button v-for="(page, i) in project.slides" :key="i" type="button" class="digital-page"
            :aria-pressed="index === i" :aria-label="'打开第 ' + (i + 1) + ' 页'" @click="index = i">
            <img :src="slideImage(i)" alt="" loading="lazy"><span><b>{{ i + 1 }}</b> {{ page.title }}</span>
            <small :class="{ 'digital-done': page.script.trim() }">{{ page.script.trim() ? '已填写' : '待撰写' }}</small>
          </button>
        </aside>
        <div class="digital-center">
          <section class="digital-preview" aria-label="课件预览">
            <div class="digital-stage-bar"><strong>画面预览</strong><small v-if="scene">{{ scene.name }} · 16:9 · 1080p</small></div>
            <div v-if="scene" ref="stage" class="digital-slide-frame" :class="{ 'has-custom-background': background }" :style="sceneStyle">
              <img v-if="background" class="digital-stage-background" :src="layerSource('background', background)" alt="">
              <div class="digital-stage-caption"><span>{{ project.title }}</span><span>{{ String(index + 1).padStart(2, '0') }} / {{ String(project.page_count).padStart(2, '0') }}</span></div>
              <div class="digital-stage-deck" :style="placement(scene.slide)">
                <video v-if="animation" :key="animation.id" :src="layerSource(pageNumber, animation)" :poster="slideImage(index)"
                  controls muted playsinline preload="metadata" aria-label="本页课件动画素材" />
                <img v-else :src="slideImage(index)" :alt="'第 ' + (index + 1) + ' 页课件预览'">
              </div>
              <div v-if="presenterRect" class="digital-stage-avatar"
                :class="{ movable: editableLayers && !locked, 'is-cutout': chosenAvatar?.cutout }"
                :style="placement([presenterRect.x, presenterRect.y, presenterRect.width, presenterRect.height])"
                @pointerdown="beginDrag($event)" @pointermove="moveDrag" @pointerup="endDrag" @pointercancel="endDrag"
                @lostpointercapture="endDrag">
                <img v-if="chosenAvatar" :src="presenterImage" :alt="chosenAvatar.name" draggable="false">
                <button v-else class="button subtle" @click="materialKind = 'avatar'"><UserRound :size="18" /> 选择讲师</button>
                <span v-if="editableLayers && !locked" class="digital-resize-handle" aria-hidden="true"
                  @pointerdown.stop="beginDrag($event, true)"></span>
              </div>
            </div>
            <img v-else class="digital-source-preview" :src="slideImage(index)" :alt="'第 ' + (index + 1) + ' 页课件预览'">
            <div v-if="studioAvailable" class="digital-scene-controls">
              <label>背景主题<select v-model="project.studio.theme" :disabled="locked" @change="changed = true">
                <option v-for="(theme, key) in studioPresets.themes" :key="key" :value="key">{{ theme.name }}</option>
              </select></label>
              <label>整课分镜<select v-model="project.studio.layout" :disabled="locked" @change="changed = true">
                <option value="auto">自动分镜</option>
                <option v-for="(item, key) in studioPresets.layouts" :key="key" :value="key">{{ item.name }}</option>
              </select></label>
              <label>本页构图<select :value="pageScene" :disabled="locked" @change="chooseScene($event.target.value)">
                <option value="auto">继承整课设置</option>
                <option v-for="(item, key) in studioPresets.layouts" :key="key" :value="key">{{ item.name }}</option>
              </select></label>
            </div>
            <div v-if="editableLayers" class="digital-layer-tools">
              <section class="digital-layer-panel">
                <h3>背景图</h3>
                <div class="actions">
                  <label class="button secondary digital-layer-upload">
                    {{ background ? '更换背景' : '上传背景' }}
                    <input type="file" accept="image/png,image/jpeg" aria-label="上传背景图" :disabled="locked" @change="pickLayer($event, 'background')">
                  </label>
                  <button v-if="background" class="button subtle" type="button" :disabled="locked" @click="changeLayer('background')">移除</button>
                </div>
                <small>{{ background?.name || 'PNG / JPEG，最大 12 MB' }}</small>
              </section>
              <section class="digital-layer-panel">
                <h3>本页课件动画</h3>
                <div class="actions">
                  <label class="button secondary digital-layer-upload">
                    {{ animation ? '更换动画' : '上传 MP4' }}
                    <input type="file" accept="video/mp4,.mp4" aria-label="上传本页动画 MP4" :disabled="locked" @change="pickLayer($event, pageNumber)">
                  </label>
                  <button v-if="animation" class="button subtle" type="button" :disabled="locked" @click="changeLayer(pageNumber)">移除</button>
                </div>
                <small>{{ animation ? animation.name + ' · ' + (animation.duration_ms / 1000).toFixed(1) + ' 秒' : '上传 PowerPoint 导出的单页视频，最大 80 MB / 120 秒' }}</small>
                <label v-if="animation">本页开始后 {{ animationCue }} 秒播放
                  <input type="range" min="0" max="60" :value="animationCue" :disabled="locked" @input="setAnimationCue($event.target.value)">
                </label>
              </section>
              <details v-if="presenterRect" class="digital-layer-panel digital-presenter-controls">
                <summary>本页讲师位置与尺寸</summary>
                <small>可拖动讲师，或拉动右下角调整画框。</small>
                <div class="digital-presenter-ranges">
                  <label>横向位置<input type="range" aria-label="讲师横向位置" min="0" :max="CANVAS_WIDTH - presenterRect.width" step="2"
                    :value="presenterRect.x" :disabled="locked" @input="setPresenter({ x: Number($event.target.value) })"></label>
                  <label>纵向位置<input type="range" aria-label="讲师纵向位置" min="0" :max="CANVAS_HEIGHT - presenterRect.height" step="2"
                    :value="presenterRect.y" :disabled="locked" @input="setPresenter({ y: Number($event.target.value) })"></label>
                  <label>宽度<input type="range" aria-label="讲师画框宽度" min="120" :max="CANVAS_WIDTH - presenterRect.x" step="2"
                    :value="presenterRect.width" :disabled="locked" @input="setPresenter({ width: Number($event.target.value) })"></label>
                  <label>高度<input type="range" aria-label="讲师画框高度" min="120" :max="CANVAS_HEIGHT - presenterRect.y" step="2"
                    :value="presenterRect.height" :disabled="locked" @input="setPresenter({ height: Number($event.target.value) })"></label>
                </div>
                <button class="button subtle" type="button" :disabled="locked || !project.studio.presenter?.[pageNumber]" @click="resetPresenter">恢复默认位置</button>
              </details>
              <section v-if="gestureEnabled && presenterRect" class="digital-layer-panel digital-gesture-panel">
                <div class="section-heading">
                  <h3>本页讲师动作</h3>
                  <div class="actions">
                    <button class="button secondary" type="button" :disabled="locked || !chosenAvatar"
                      @click="openGestureUpload">上传绿幕动作</button>
                    <button v-if="motionPresets.length" class="button secondary" type="button"
                      :disabled="locked || !chosenAvatar?.cutout" title="使用透明讲师形象生成短动作"
                      @click="openMotionForm"><Sparkles :size="15" /> 生成讲师动作</button>
                  </div>
                </div>
                <small v-if="motionPresets.length && chosenAvatar && !chosenAvatar.cutout">使用透明形象可生成讲师动作。</small>
                <small v-if="halfBodyClip">已安排半身动作，整课的讲师出镜页统一使用半身取景。</small>
                <div class="digital-presenter-ranges">
                  <label>动作素材<select :value="currentGesture?.gesture_id || ''" :disabled="locked || !chosenAvatar"
                    @change="setGesture($event.target.value)">
                    <option value="">不插入动作</option>
                    <option v-for="clip in availableGestures" :key="clip.id" :value="clip.id">{{ clip.name }}{{ clip.half_body ? ' · 半身' : '' }}</option>
                  </select></label>
                  <label v-if="currentGesture">动作位置<select :value="currentGesture.after" :disabled="locked"
                    @change="setGesture(currentGesture.gesture_id, $event.target.value)">
                    <option :value="0">本页开场</option>
                    <option v-for="(sentence, i) in sentences" :key="i" :value="i + 1">第 {{ i + 1 }} 句后 · {{ sentence.slice(0, 25) }}</option>
                  </select></label>
                </div>
                <div class="actions">
                  <button class="button secondary" type="button" :disabled="locked || !availableGestures.length || !sentences.length"
                    @click="suggestGesture"><Sparkles :size="15" /> AI 建议动作</button>
                  <button v-if="currentGesture" class="button subtle" type="button" :disabled="locked" @click="setGesture('')">取消本页动作</button>
                </div>
                <p v-if="gestureNotice" class="muted" role="status">{{ gestureNotice }}</p>
                <small v-else>{{ currentGesture ? '成片在选定位置暂停口播并播放动作。试看从动作附近开始。' : '为当前形象上传动作后，可在其他课程中复用。' }}</small>
                <details v-if="availableGestures.length">
                  <summary>管理当前形象的动作素材</summary>
                  <article v-for="clip in availableGestures" :key="clip.id" class="digital-gesture-item">
                    <span>{{ clip.name }} · {{ (clip.duration_ms / 1000).toFixed(1) }} 秒</span>
                    <a class="text-link" :href="'/api' + workspace + '/gestures/' + clip.id" target="_blank" rel="noopener">查看原片</a>
                    <button class="button subtle" type="button" :disabled="locked || clip.id === gesturePreview?.id" @click="deleteGesture(clip)">删除素材</button>
                  </article>
                </details>
              </section>
            </div>
            <p v-if="studioError" class="muted" role="status">
              {{ studioError }} <button type="button" class="button subtle" @click="loadStudio">重试</button>
            </p>
            <p v-else-if="!project.studio" class="muted">课件已载入。当前后端版本支持基础编辑，重启新版后端后可使用分镜和本页试看。</p>
            <p v-else-if="studioLoading" class="muted" role="status">正在读取分镜设置</p>
            <p v-else-if="sceneKey(index) === 'pip'" class="muted">讲师画面覆盖课件右下角，可在预览中检查是否挡住内容。</p>
            <div class="digital-page-nav">
              <button class="button subtle icon-only" aria-label="上一页" :disabled="!index" @click="index--"><ChevronLeft :size="18" /></button>
              <span>{{ index + 1 }} / {{ project.page_count }}</span>
              <button class="button subtle icon-only" aria-label="下一页" :disabled="index + 1 === project.page_count" @click="index++"><ChevronRight :size="18" /></button>
            </div>
          </section>
          <section class="digital-script">
            <div class="section-heading"><h2>第 {{ index + 1 }} 页口播稿</h2><small>{{ slide.script.length }} / 1500 字</small></div>
            <div class="actions">
              <button class="button secondary" :disabled="locked || !slide.script.trim() || !chosenVoice" @click="act('audio', 'page')"><Headphones :size="16" /> 试听本页讲稿</button>
              <button v-if="studioAvailable" class="button secondary" :disabled="locked || !slide.script.trim() || !chosenVoice || (scene?.avatar && !chosenAvatar)"
                :title="hasPageGesture ? '试看动作附近最多 12 秒的成片' : '生成本页开头最多 12 秒的成片'"
                @click="act('preview', 'page')"><Film :size="16" /> {{ hasPageGesture ? '试看动作' : '试看本页' }}</button>
              <button class="button subtle" :disabled="locked || !readable(slide)" @click="act('scripts', 'page')"><Sparkles :size="15" /> AI 生成本页</button>
              <button class="button subtle" :disabled="locked || !missingPages" @click="act('scripts')">补齐空白页</button>
            </div>
            <audio v-if="project.audio_available && !changed && job.page === index + 1" :key="job.id" :src="audio" controls aria-label="播放本页合成讲稿" />
            <video v-if="project.preview_available && !changed && job.page === index + 1"
              class="digital-short-preview" :key="job.id" :src="videoPreview" controls playsinline preload="metadata" aria-label="本页成片试看片段" />
            <textarea v-model="slide.script" :disabled="locked" maxlength="1500" rows="7" aria-label="本页口播稿"
              placeholder="输入讲稿，或用本页课件和讲者备注生成初稿。" @input="scriptChanged" />
            <p v-if="!readable(slide)" class="muted">本页无可读文字，可以查看预览后手动撰写。</p>
            <details v-if="slide.notes"><summary>原课件讲者备注</summary><p>{{ slide.notes }}</p></details>
          </section>
        </div>
        <aside class="digital-materials" aria-label="讲师形象与声音">
          <nav class="digital-material-kind" aria-label="素材类型">
            <button class="button" :class="materialKind === 'avatar' ? 'secondary' : 'subtle'" :aria-pressed="materialKind === 'avatar'" @click="materialKind = 'avatar'"><UserRound :size="17" /> 形象</button>
            <button class="button" :class="materialKind === 'voice' ? 'secondary' : 'subtle'" :aria-pressed="materialKind === 'voice'" @click="materialKind = 'voice'"><Mic :size="17" /> 声音</button>
          </nav>
          <nav class="digital-material-source" aria-label="素材来源">
            <button class="button subtle" :aria-pressed="materialSource === 'official'" @click="materialSource = 'official'">官方素材</button>
            <button class="button subtle" :aria-pressed="materialSource === 'mine'" @click="materialSource = 'mine'">我的素材</button>
            <RouterLink class="text-link" :to="{ path: workspace, query: { tab: materialKind, source: materialSource } }">管理</RouterLink>
          </nav>
          <p v-if="chosenAvatar || chosenVoice" class="digital-selection">
            {{ materialKind === 'avatar' ? (chosenAvatar?.name || '请选择形象') : (chosenVoice?.name || '请选择声音') }}
          </p>
          <div :class="materialKind === 'avatar' ? 'digital-avatar-grid' : 'digital-voice-options'">
            <article v-for="asset in visibleMaterials" :key="asset.id" :class="{ 'digital-material-active': project[asset.kind] === asset.id }">
              <button class="digital-material-pick" :aria-pressed="project[asset.kind] === asset.id" :disabled="locked || asset.unavailable"
                @click="chooseMaterial(asset)">
                <img v-if="asset.kind === 'avatar'" :src="preview(asset.id)" :class="{ 'is-cutout': asset.cutout }" alt="">
                <span>{{ asset.name }}</span><small v-if="asset.count != null">{{ asset.unavailable ? '待指定参考样本' : asset.count + ' 条样本' }}</small>
              </button>
              <audio v-if="asset.kind === 'voice' && !asset.unavailable" :src="preview(asset.previewId || asset.id)"
                controls :preload="asset.preset ? 'metadata' : 'none'" :aria-label="'试听 ' + asset.name" />
            </article>
          </div>
          <p v-if="!visibleMaterials.length" class="muted">此分类暂无素材。</p>
        </aside>
      </div>
      <section v-if="project.has_video" class="panel digital-output">
        <div class="section-heading"><h2>课程视频{{ project.video_is_previous || changed ? '（上次生成）' : '' }}</h2>
          <a class="button secondary" :href="video + '?download=true'" download><Download :size="16" /> 导出 MP4</a></div>
        <video :key="project.updated_at" :src="video" controls playsinline preload="metadata" />
      </section>
    </template>
    <Modal :open="!!gestureForm" title="上传教学动作" @close="!busy && (gestureForm = null)">
      <form v-if="gestureForm" class="form digital-form" @submit.prevent="addGesture">
        <p class="muted">用于 {{ gestureForm.avatar }}。建议同一服装和机位，动作从自然站姿开始并回到原位。</p>
        <label>动作名称<input name="name" required maxlength="100" placeholder="例如：指向左侧课件"></label>
        <label>绿幕 MP4<input type="file" name="file" accept="video/mp4,.mp4" required></label>
        <label v-if="chosenAvatar?.cutout">动作取景<select name="half_body">
          <option value="false">与选择的讲师原图一致</option>
          <option value="true">与 AI 动作半身取景一致</option>
        </select></label>
        <p class="muted">支持 0.5 至 6 秒，最大 32 MB。只使用画面。</p>
        <label class="digital-consent"><input name="consent" type="checkbox" value="true" required>我有权使用这段动作素材。</label>
        <p v-if="gestureUploadError" class="error" role="alert">{{ gestureUploadError }}</p>
        <footer class="actions"><button type="button" class="button subtle" :disabled="busy" @click="gestureForm = null">取消</button>
          <button class="button primary" :disabled="busy">{{ busy ? '正在上传…' : '上传动作' }}</button></footer>
      </form>
    </Modal>
    <Modal :open="!!motionForm" title="生成讲师动作" @close="!busy && (motionForm = null)">
      <form v-if="motionForm" class="form digital-form" @submit.prevent="generateMotion">
        <p class="muted">使用 {{ chosenAvatar?.name }} 生成短动作，完成后可查看原片并安排进分镜。</p>
        <label>预设动作<select :value="motionForm.pose" @change="selectMotion($event.target.value)">
          <option v-for="[pose, label] in motionPresets" :key="pose" :value="pose">{{ label }}</option>
        </select></label>
        <label>素材名称<input v-model="motionForm.name" required maxlength="100"></label>
        <p v-if="motionError" class="error" role="alert">{{ motionError }}</p>
        <footer class="actions"><button type="button" class="button subtle" :disabled="busy" @click="motionForm = null">取消</button>
          <button class="button primary" :disabled="busy">{{ busy ? '正在提交…' : '开始生成' }}</button></footer>
      </form>
    </Modal>
    <Modal :open="deleting" title="删除数字课程" @close="!busy && (deleting = false)">
      <p>确定删除这个项目及其生成的视频？</p>
      <div class="actions"><button class="button subtle" :disabled="busy" @click="deleting = false">取消</button>
        <button class="button primary" :disabled="busy" @click="remove">确认删除</button></div>
    </Modal>
  </div>
</template>
