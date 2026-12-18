/**
 * Which persisted keys are machine-level UI preferences (#145213).
 *
 * Only these leave localStorage for the machine's shared store, so native
 * Desktop and every browser that opens this machine's Webapp show the same
 * choices. Scoped families keep their scope inside the key name (a
 * `….profile.<name>` or per-connection suffix): only the location changes.
 *
 * Deliberately NOT here (they stay in this browser/window):
 * - credentials, grants and connection config: gateway registry, custom model
 *   endpoints, plugin decisions and preview-script grants, embed permissions;
 * - per-window or per-device runtime state: layout tree, open tiles and tabs,
 *   last route/session, scroll, zoom, pet and popout geometry, keep-awake;
 * - drafts, queues, journals and caches: composer queue, in-flight turns,
 *   pending/prepared submissions, previews, pricing, backend skin cache, the
 *   "provider configured" onboarding cache (each backend answers that itself);
 * - one-off notices: butterbar, update and real-profile prompts.
 */

const SHARED_KEYS: ReadonlySet<string> = new Set([
  // Appearance.
  'mercury-desktop-theme-v2',
  'mercury-desktop-mode-v1',
  'mercury-desktop-profile-themes-v1',
  'mercury-desktop-profile-modes-v1',
  'mercury-desktop-user-themes-v1',
  'mercury.desktop.backdrop.v1',
  'mercury.desktop.chat-text-scale.v1',
  'mercury.desktop.edgeHoverReveal.v1',
  'mercury.desktop.interfaceMode.v1',
  'mercury.desktop.portalAccent.v1',
  'mercury.desktop.portalArtwork.v1',
  'mercury.desktop.portalDensity.v1',
  'mercury.desktop.portalReadingWidth.v1',
  'mercury.desktop.portalSidebarStyle.v1',
  'mercury.desktop.textDirection',
  'mercury.desktop.translucency.v2',
  'mercury.desktop.user-bubble-transparency.v1',
  // Sessions sidebar and profile rail.
  'mercury.desktop.agentShell.v1',
  'mercury.desktop.agentsGroupedByWorkspace',
  'mercury.desktop.profileColors',
  'mercury.desktop.profileOrder',
  'mercury.desktop.profileRailVisible',
  'mercury.desktop.sessionListDensity',
  'mercury.desktop.sessionOrder',
  'mercury.desktop.sessionOrder.manual',
  'mercury.desktop.showAllProfiles',
  'mercury.desktop.sidebarAgentsGrouped.allProfiles',
  'mercury.desktop.sidebarCardRows',
  'mercury.desktop.sidebarGrouping',
  'mercury.desktop.sidebarGrouping.allProfiles',
  'mercury.desktop.sidebarHideMessaging',
  'mercury.desktop.sidebarRowMeta',
  'mercury.desktop.sidebarShowAllSessions',
  'mercury.desktop.sidebarShowArchived',
  'mercury.desktop.sidebarSortKey',
  // Status bar.
  'mercury.desktop.statusbarHidden.v2',
  'mercury.desktop.statusbarOrder.v1',
  'mercury.desktop.statusbarVisible.v2',
  // Transcript and tools.
  'mercury.desktop.hideThreadTimeline',
  'mercury.desktop.reasoning.collapsedByDefault',
  'mercury.desktop.toolView.hideCodeDiffs',
  'mercury.desktop.toolView.technical',
  // Shell, panes and behaviour.
  'mercury.desktop.alwaysExternalLinks.v1',
  'mercury.desktop.capabilities.catalogCardView',
  'mercury.desktop.composerAutopredict.v1',
  'mercury.desktop.composerPopout.enabled',
  'mercury.desktop.composerPopout.gesturesEnabled',
  'mercury.desktop.files.showIgnored',
  'mercury.desktop.keybinds',
  'mercury.desktop.layoutPresets.v2',
  'mercury.desktop.panesFlipped',
  'mercury.desktop.tabStripDefault',
  'mercury.desktop.titlebarAppActions',
  // Guidance: what the user already skipped, saw or dismissed does not come
  // back in every new browser or origin (#145600).
  'mercury-onboarding-skipped-v1',
  'mercury.desktop.guidance.v1',
  'mercury.desktop.tips.last.v1',
  'mercury.desktop.tips.next.v1',
  'mercury.desktop.tips.retired.v1',
  'mercury.desktop.tips.rotation.v1',
  'mercury.desktop.tips.shownAt.v1',
  'mercury.desktop.tours.v1',
  // Sound and media.
  'mercury.desktop.autoSpeakReplies',
  'mercury.desktop.completionSoundVariantId',
  'mercury.desktop.completionSoundVolume',
  'mercury.desktop.hapticsMuted',
  'mercury.desktop.videoPlaybackSpeed',
  // Model picker.
  'mercury.desktop.collapsed-providers',
  'mercury.desktop.favorite-models',
  // visible-models is a diff against known-models: they only make sense together.
  'mercury.desktop.known-models',
  'mercury.desktop.model-presets',
  'mercury.desktop.visible-models'
])

/** Families whose scope rides in the key suffix (gateway aliases/order/collapsed). */
const SHARED_PREFIXES: readonly string[] = ['mercury.desktop.sidebar.gatewayGroups.v1.']

export function isSharedPreferenceKey(key: string): boolean {
  return SHARED_KEYS.has(key) || SHARED_PREFIXES.some(prefix => key.startsWith(prefix))
}
