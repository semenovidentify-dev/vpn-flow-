package org.olcbox.app.ui.features.home
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_retry
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_details
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_error_help
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_failure_caption
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_connection
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_parameters
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_server_one
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_server_list
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_working
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_version
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_rule_hint
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_reconnect
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_close
import multiplatform_app.sharedui.generated.resources.obhodus_pdf_replace_server
import org.olcbox.app.ui.icons.ObhodusPdfIcons
import androidx.compose.foundation.BorderStroke
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.foundation.Image
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.AlignmentLine
import androidx.compose.ui.layout.HorizontalAlignmentLine
import androidx.compose.ui.unit.Constraints
import org.jetbrains.compose.resources.painterResource
import multiplatform_app.sharedui.generated.resources.obhodus_on
import multiplatform_app.sharedui.generated.resources.obhodus_off
import multiplatform_app.sharedui.generated.resources.obhodus_starting
import multiplatform_app.sharedui.generated.resources.obhodus_stopping
import multiplatform_app.sharedui.generated.resources.obhodus_failed
import multiplatform_app.sharedui.generated.resources.obhodus_reconnecting
import multiplatform_app.sharedui.generated.resources.obhodus_technical_stopping
import multiplatform_app.sharedui.generated.resources.obhodus_technical_reconnecting
import multiplatform_app.sharedui.generated.resources.obhodus_setup
import multiplatform_app.sharedui.generated.resources.obhodus_setup_art
import multiplatform_app.sharedui.generated.resources.settings_title
import org.olcbox.app.ui.theme.ObhodusLime
import org.olcbox.app.ui.theme.ObhodusLavender
import org.olcbox.app.ui.theme.ObhodusInk
import org.olcbox.app.ui.theme.obhodusSettingsIconColor

import multiplatform_app.sharedui.generated.resources.route_connected_363
import multiplatform_app.sharedui.generated.resources.route_connecting_363
import multiplatform_app.sharedui.generated.resources.route_reconnecting_363
import multiplatform_app.sharedui.generated.resources.route_stopping_363
import multiplatform_app.sharedui.generated.resources.route_failed_363
import multiplatform_app.sharedui.generated.resources.route_loading_363
import multiplatform_app.sharedui.generated.resources.route_profile_missing_363
import multiplatform_app.sharedui.generated.resources.route_server_missing_363
import multiplatform_app.sharedui.generated.resources.route_no_wifi_363
import multiplatform_app.sharedui.generated.resources.route_no_lte_363
import multiplatform_app.sharedui.generated.resources.route_wait_363
import multiplatform_app.sharedui.generated.resources.route_ready_363
import multiplatform_app.sharedui.generated.resources.route_disconnect_363
import multiplatform_app.sharedui.generated.resources.route_cancel_363
import multiplatform_app.sharedui.generated.resources.route_unblock_363
import multiplatform_app.sharedui.generated.resources.route_configure_363
import multiplatform_app.sharedui.generated.resources.Res
import org.jetbrains.compose.resources.stringResource
import multiplatform_app.sharedui.generated.resources.add_connection
import multiplatform_app.sharedui.generated.resources.app_settings
import multiplatform_app.sharedui.generated.resources.lock_admin
import multiplatform_app.sharedui.generated.resources.settings_diagnostics
import multiplatform_app.sharedui.generated.resources.split_tunneling
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.offset
import androidx.compose.animation.Crossfade
import multiplatform_app.sharedui.generated.resources.add_paste
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick as semanticsOnClick
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.TextButton
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.key
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.selected
import kotlinx.coroutines.launch
import androidx.compose.runtime.setValue
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.sp
import org.olcbox.app.ui.components.kit.PkActionKind
import org.olcbox.app.ui.theme.LocalVpnFlowDashboard
import org.olcbox.app.ui.activities.LocalHomeSettingsArtworkBounds369
import org.olcbox.app.ui.activities.reportHomeSettingsArtwork369
import org.olcbox.app.ui.features.home.components.locationDisplayParts
import multiplatform_app.sharedui.generated.resources.flow_add_server
import multiplatform_app.sharedui.generated.resources.flow_connect
import multiplatform_app.sharedui.generated.resources.flow_disconnect
import multiplatform_app.sharedui.generated.resources.flow_server
import multiplatform_app.sharedui.generated.resources.flow_select_server
import multiplatform_app.sharedui.generated.resources.status_connected
import multiplatform_app.sharedui.generated.resources.status_connecting
import multiplatform_app.sharedui.generated.resources.status_not_connected
import multiplatform_app.sharedui.generated.resources.action_cancel
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material3.IconButton
import multiplatform_app.sharedui.generated.resources.remove_location_question
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import org.olcbox.app.data.model.LocationConfig
import org.olcbox.app.net.OlcrtcSlots
import org.olcbox.app.ui.components.kit.PkAction
import org.olcbox.app.ui.components.kit.PkActionBar
import org.olcbox.app.ui.components.kit.PkBoardHead
import org.olcbox.app.ui.components.kit.PkHairline
import org.olcbox.app.ui.components.kit.PkHeaderAction
import org.olcbox.app.ui.components.kit.PkHeaderRow
import org.olcbox.app.ui.components.kit.PkStatusStrip
import org.olcbox.app.ui.components.kit.PkVersionFooter
import org.olcbox.app.ui.components.kit.ThroughputWindow
import org.olcbox.app.ui.components.kit.pkScreenBackground
import org.olcbox.app.ui.components.kit.pkTopBarsPadding
import org.olcbox.app.ui.features.home.components.BoardFilterChips
import org.olcbox.app.ui.features.home.components.BoardModel
import org.olcbox.app.ui.features.home.components.RelayNotice
import org.olcbox.app.ui.features.home.components.RoomBoard
import org.olcbox.app.ui.features.locations.PingsState
import org.olcbox.app.ui.icons.PkIcons

/**
 * The home screen with no view models in it.
 *
 * Split out so the layout can be rendered from a test with fabricated data — a
 * redesign that cannot be looked at until it is on a phone is a redesign built
 * blind — and so the two-pane layout has one body to rearrange rather than two
 * to keep in step.
 */

/** The pinned bands: what the header, the status strip and the board head show. */
@Immutable
data class HomeChrome(
    val tag: String,
    val statusLabel: String,
    /** Deferred: these move every second — see PkStatusStrip. */
    val statusMeta: () -> String,
    val statusValue: () -> String,
    val isActive: Boolean,
    val isBusy: Boolean,
    /**
     * The session's traffic by the second, or null where nothing counts it and
     * the strip has no chart. One object for the model's life; its readers are
     * told when it moves.
     */
    val traffic: ThroughputWindow?,
    val notice: String?,
    /** Whether [notice] is a failure the user may wave away, rather than a block. */
    val noticeDismissible: Boolean,
    val heading: String,
    val sortLabel: String,
    val action: PkAction,
    val showAppSettingsButton: Boolean,
    val showSplitTunnelingButton: Boolean,
    val showLock: Boolean,
    /** A second button beside [action]: Disconnect, while the tunnel holds for a server to be picked. */
    val secondaryAction: PkAction? = null,
    val presentationStopping: Boolean = false,
    val presentationFailure: Boolean = false
)

/** Everything the scrolling list needs to draw itself. */
@Immutable
data class HomeBoard(
    val model: BoardModel,
    val selectedLocationId: String?,
    val isConnected: Boolean,
    val pingsState: PingsState,
    val pingsStale: Boolean = false,
    val olcrtcSlots: Map<String, OlcrtcSlots>,
    val occupancyHistory: Map<String, List<Float>>,
    /** Storage ids whose room key the coordinator no longer recognises. */
    val revokedKeys: Set<String>,
    val transportFilter: String?,
    val isRefreshingSubscriptions: Boolean,
    val refreshingSubscriptionUrl: String?,
    /** Server lists whose first row is the virtual Lowest selector. */
    val lowestSubscriptionUrls: Set<String>,
    /** Server lists whose rows are folded away. The settings', so that it outlasts the process. */
    val foldedSubscriptionUrls: Set<String>,
    val collapsible: Boolean,
    val showSettings: Boolean,
    val showCustomLocation: Boolean,
    val showGetSubscription: Boolean
)

/** One place for every callback, so the signature below stays readable. */
@Immutable
data class HomeCallbacks(
    val onBrandTap: () -> Unit,
    val onDiagnosticsClick: () -> Unit,
    val onLockClick: () -> Unit,
    val onSplitTunnelingClick: () -> Unit,
    val onAddClick: () -> Unit,
    val onSettingsClick: () -> Unit,
    val onSortClick: () -> Unit,
    val onFilterSelected: (String?) -> Unit,
    val onActionClick: () -> Unit,
    val onDismissNotice: () -> Unit,
    val onPullToRefresh: () -> Unit,
    val onLocationSelected: (String) -> Unit,
    val onLowestSelected: (subscriptionUrl: String, fallbackLocationId: String) -> Unit,
    val onFoldToggle: (subscriptionUrl: String) -> Unit,
    val onPinToggle: (locationId: String) -> Unit,
    val onLocationSettingsClick: (String) -> Unit,
    val onMeasure: (List<String>) -> Unit,
    val onRefreshSubscriptionClick: (String) -> Unit,
    val onDeleteLocationClick: (String) -> Unit,
    val onDeleteSubscriptionClick: (String) -> Unit,
    val onOpenUrl: (String) -> Unit,
    val onAddLocationClick: () -> Unit,
    val onGetSubscriptionClick: () -> Unit,
    val canPing: (LocationConfig) -> Boolean,
    /** The press of [HomeChrome.secondaryAction]. */
    val onSecondaryActionClick: () -> Unit = {}
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreenContent(
    chrome: HomeChrome,
    board: HomeBoard,
    callbacks: HomeCallbacks,
    scrollState: ScrollState,
    snackbarHostState: SnackbarHostState,
    modifier: Modifier = Modifier
) {
    if (LocalVpnFlowDashboard.current) {
        FlowHome(chrome, board, callbacks, scrollState, snackbarHostState, modifier)
        return
    }
    BoxWithConstraints(modifier = modifier.fillMaxSize().then(pkScreenBackground())) {
        // App Review ran on an iPad Air. A phone layout stretched across it reads
        // as a template on its own, whatever is drawn inside — the seat pips grow
        // to a foot wide and the names float alone on the left.
        //
        // A width breakpoint rather than material3-window-size-class: the question
        // is "is there room for two panes", the answer is a number, and the
        // desktop gets the same layout for free without a new dependency.
        val twoPane = maxWidth >= TWO_PANE_BREAKPOINT
        // The status strip and the board's head stay over the list where the
        // screen has the height for them and a list besides. Where it does not —
        // a small phone, or any phone with the text set large — they scroll away
        // with the list they head, and what is pinned is the brand and its buttons.
        val headPinned = twoPane || headStaysPinned(maxHeight, LocalDensity.current.fontScale)

        Scaffold(
            modifier = Modifier.fillMaxSize(),
            containerColor = Color.Transparent,
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {
                Column(modifier = Modifier.pkTopBarsPadding()) {
                    HomeHeader(chrome, callbacks, showAdd = !board.model.isEmpty)
                    if (board.model.isEmpty && !twoPane) {
                        // Empty state owns its status and single primary action.
                    } else if (headPinned) {
                        HomeStatus(chrome, callbacks)
                        HomeBoardHead(chrome, board, callbacks, twoPane = twoPane)
                    } else {
                        // What went wrong stays in sight wherever the list has
                        // been scrolled to; a failure nobody sees is one nobody
                        // can act on.
                        HomeNotice(chrome, callbacks, below = false)
                        PkHairline()
                    }
                }
            },
            bottomBar = {
                // On one pane the bar spans the screen. On two it belongs under
                // the room it acts on, which is the right one.
                if (!twoPane) {
                    PkActionBar(
                        action = chrome.action,
                        onClick = callbacks.onActionClick,
                        secondary = chrome.secondaryAction,
                        onSecondaryClick = callbacks.onSecondaryActionClick
                    )
                }
            }
        ) { innerPadding ->
            if (board.model.isEmpty && !twoPane) {
                Box(
                    modifier = Modifier.fillMaxSize().padding(innerPadding).padding(horizontal = 24.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        modifier = Modifier.fillMaxWidth().verticalScroll(scrollState).padding(vertical = 16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Box(Modifier.size(80.dp).background(Color(0xFFFFE9E4), CircleShape), contentAlignment = Alignment.Center) {
                            Icon(PkIcons.Shield, contentDescription = null, tint = Color(0xFFFF563F), modifier = Modifier.size(36.dp))
                        }
                        Spacer(Modifier.height(20.dp))
                        Text(chrome.statusLabel.lowercase().replaceFirstChar { it.titlecase() }, style = MaterialTheme.typography.headlineSmall, color = MaterialTheme.colorScheme.onSurface, textAlign = TextAlign.Center)
                        Spacer(Modifier.height(8.dp))
                        Text(chrome.statusMeta(), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
                        HomeNotice(chrome, callbacks, below = true)
                        if (board.showCustomLocation) {
                            Spacer(Modifier.height(20.dp))
                            HomeRoomBoard(board, callbacks)
                        }
                    }
                }
            } else if (twoPane) {
                Row(modifier = Modifier.fillMaxSize().padding(innerPadding)) {
                    HomeBoardColumn(
                        board = board,
                        callbacks = callbacks,
                        scrollState = scrollState,
                        modifier = Modifier.weight(BOARD_PANE_WEIGHT)
                    )
                    Column(modifier = Modifier.weight(DETAIL_PANE_WEIGHT).fillMaxHeight()) {
                        Column(
                            modifier = Modifier
                                .weight(1f)
                                .verticalScroll(rememberScrollState())
                                .padding(top = 6.dp)
                        ) {
                            RoomDetailPane(board = board, callbacks = callbacks)
                        }
                        PkActionBar(
                            action = chrome.action,
                            onClick = callbacks.onActionClick,
                            secondary = chrome.secondaryAction,
                            onSecondaryClick = callbacks.onSecondaryActionClick
                        )
                    }
                }
            } else {
                HomeBoardColumn(
                    board = board,
                    callbacks = callbacks,
                    scrollState = scrollState,
                    modifier = Modifier.fillMaxSize().padding(innerPadding),
                    head = if (headPinned) {
                        null
                    } else {
                        {
                            Spacer(Modifier.height(12.dp))
                            HomeStatus(chrome, callbacks, withNotice = false)
                            HomeBoardHead(chrome, board, callbacks, twoPane = false)
                        }
                    }
                )
            }
        }
    }
}


/** The personal VPN dashboard: one primary action and direct server controls. */
@Composable
private fun SessionTime37(tick:()->String, elapsed:()->Long?, modifier:Modifier,
                          style:androidx.compose.ui.text.TextStyle, color:Color) {
    // Read the existing lifecycle-aware tick only in this small composable.
    // The fallback value is intentionally not displayed during a status race.
    tick()
    val duration = elapsed() ?: return
    Text(org.olcbox.app.ui.features.home.components.formatSessionDuration(duration),
        modifier=modifier, style=style, color=color, softWrap=false)
}

private val PrimaryCenterAlignment372=HorizontalAlignmentLine { first,second -> minOf(first,second) }

@Composable
private fun FlowHome(
    chrome: HomeChrome,
    board: HomeBoard,
    callbacks: HomeCallbacks,
    scrollState: ScrollState,
    snackbarHostState: SnackbarHostState,
    modifier: Modifier
) {
    if (!chrome.showAppSettingsButton) {
        LegacyFlowHome(chrome, board, callbacks, scrollState, snackbarHostState, modifier)
        return
    }
    val locations = remember(board.model.subscriptionGroups, board.model.customLocations) {
        board.model.subscriptionGroups.flatMap { it.locations } + board.model.customLocations
    }
    val scheme = MaterialTheme.colorScheme
    val selected = locations.firstOrNull { it.storageId == board.selectedLocationId }
    val serverScrollScope = rememberCoroutineScope()
    // A filter from the old board must not silently hide a server in this UI.
    LaunchedEffect(board.transportFilter) {
        if (board.transportFilter != null) callbacks.onFilterSelected(null)
    }
    val awg=LocalAwgHomeControlLab.current
    val routes=LocalHomeRoutes362.current
    val reportArtwork369=LocalHomeSettingsArtworkBounds369.current
    val empty = locations.isEmpty()&&awg==null&&routes?.wifiProfile!=true
    val choose = awg==null&&!empty && selected == null && !chrome.isActive && !chrome.isBusy
    val busy = awg?.phase==ObhodusPhase.Connecting || (awg==null&&chrome.action.kind == PkActionKind.Busy)
    val rtcReady369=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
    val adaptive369=routes?.choice369(rtcReady369)
    val blocked=if(routes!=null&&adaptive369!=null)
        adaptiveBlock369(adaptive369,routes.systemManaged,chrome.action.kind==PkActionKind.Blocked)!=AdaptiveBlock369.None
    else awg==null&&!empty&&chrome.action.kind==PkActionKind.Blocked
    val label = awg?.actionLabel ?: when {
        empty -> stringResource(Res.string.add_paste)
        choose -> stringResource(Res.string.flow_select_server)
        busy -> stringResource(Res.string.action_cancel)
        blocked -> chrome.action.label
        chrome.isActive -> stringResource(Res.string.flow_disconnect)
        else -> stringResource(Res.string.flow_connect)
    }
    val phase=if(routes!=null&&adaptive369!=null)
        if(adaptive369.failed && routes.servicePhase==ObhodusPhase.Reconnecting)
            ObhodusPhase.Reconnecting
        else adaptiveDisplayPhase369(adaptive369,routes.servicePhase,routes.wifi.phase,routes.lte.phase)
    else awg?.phase ?: obhodusPhase(chrome.isActive, chrome.isBusy,
        chrome.presentationStopping, chrome.presentationFailure)
    val status = if (empty&&(routes==null||phase==ObhodusPhase.Disconnected)) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.obhodus_on)
        ObhodusPhase.Connecting -> stringResource(Res.string.obhodus_starting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_stopping)
        ObhodusPhase.Failed -> stringResource(Res.string.obhodus_failed)
        ObhodusPhase.Disconnected -> stringResource(Res.string.obhodus_off)
    }
    val technical = if (empty&&(routes==null||phase==ObhodusPhase.Disconnected)) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.status_connected)
        ObhodusPhase.Connecting -> stringResource(Res.string.status_connecting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_technical_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_technical_stopping)
        else -> stringResource(Res.string.status_not_connected)
    }.replaceFirstChar { it.titlecase() }
    val connected = phase == ObhodusPhase.Connected
    val connectedRoute371=if(connected&&!blocked&&adaptive369?.active==true)when(adaptive369?.route){
        AdaptiveRoute369.Wifi->"Wi-Fi"
        AdaptiveRoute369.Lte->"LTE"
        else->null
    }else null
    val panelTechnical371=if(connectedRoute371!=null)"$technical · $connectedRoute371" else technical
    val motionSession = remember { ObhodusMotionSession(phase) }
    var lastMotion by rememberSaveable { mutableStateOf(-1) }
    var motionRevision by remember { mutableStateOf(0) }
    var details by remember(phase) { mutableStateOf(false) }
    var pendingHaptic by remember { mutableStateOf(0) }
    val haptic = LocalObhodusHaptic.current
    val displayLabel = if (awg==null&&!empty && !choose && !blocked && phase == ObhodusPhase.Failed)
        stringResource(Res.string.obhodus_pdf_retry) else label
    val failed = (routes!=null||!empty) && phase == ObhodusPhase.Failed
    val adaptiveNotice371=routes!=null&&!blocked&&!(adaptive369?.route==AdaptiveRoute369.Wifi&&chrome.action.kind==PkActionKind.Blocked)&&chrome.notice!=null
    val detailsAvailable371=failed||adaptiveNotice371
    val errorText=if(failed)chrome.notice?:chrome.statusMeta() else if(adaptiveNotice371)chrome.notice.orEmpty() else ""


    val onPrimaryAction: () -> Unit = {
        if(awg!=null)awg.onStop()
        else if (empty) callbacks.onAddClick()
        else if (choose) {
            if (chrome.showAppSettingsButton) callbacks.onSettingsClick()
            else serverScrollScope.launch { scrollState.animateScrollTo(scrollState.maxValue) }
        } else {
            if (!empty && !blocked && !busy &&
                (phase == ObhodusPhase.Disconnected || phase == ObhodusPhase.Failed)) {
                pendingHaptic = 1
                haptic(ObhodusPhase.Connecting)
                lastMotion = motionSession.begin(lastMotion)
                motionRevision++
            } else if (phase == ObhodusPhase.Connecting || phase == ObhodusPhase.Reconnecting) {
                pendingHaptic = 0
                haptic(ObhodusPhase.Stopping)
                motionSession.cancel()
                motionRevision++
            }
            if (phase == ObhodusPhase.Connected) pendingHaptic = 2
            callbacks.onActionClick()
        }
    }
    LaunchedEffect(phase) {
        when {
            pendingHaptic == 1 && (phase == ObhodusPhase.Connected || phase == ObhodusPhase.Failed) -> {
                pendingHaptic = 0
                haptic(phase)
            }
            pendingHaptic == 2 && phase == ObhodusPhase.Disconnected -> {
                pendingHaptic = 0
                haptic(phase)
            }
            pendingHaptic == 2 && phase == ObhodusPhase.Failed -> pendingHaptic = 0
            pendingHaptic == 1 && phase == ObhodusPhase.Disconnected -> pendingHaptic = 0
            else -> Unit
        }
    }
    if (details && detailsAvailable371) {
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { details = false },
            title = { Text(stringResource(Res.string.obhodus_pdf_details)) },
            text = { Text(errorText.ifBlank { stringResource(Res.string.obhodus_pdf_error_help) }) },
            dismissButton = if(adaptiveNotice371&&chrome.noticeDismissible) ({
                TextButton(onClick={ callbacks.onDismissNotice();details=false }) { Text("Скрыть") }
            }) else null,
            confirmButton = { TextButton(onClick = { details = false }) {
                Text(stringResource(Res.string.obhodus_pdf_close))
            } }
        )
    }
    val portal37=if(routes!=null)rememberFullPortal37(phase,blocked,
        globallyConfirmed=routes.servicePhase==ObhodusPhase.Connected&&adaptive369?.active==true) else null
    val fullPortalBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    Box(modifier.fillMaxSize()) {
    if(portal37!=null) FullPortalArtwork37(portal37,Modifier.matchParentSize().capturePortalBounds37(fullPortalBounds37))
    Scaffold(
        modifier = Modifier.fillMaxSize(),
        containerColor = if(routes!=null)Color.Transparent else scheme.background,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            Row(Modifier.background(if(routes!=null)Color.Transparent else scheme.background).pkTopBarsPadding().fillMaxWidth().padding(start = 20.dp, end = 16.dp).heightIn(min = if(routes!=null)48.dp else 60.dp),
                verticalAlignment = Alignment.CenterVertically) {
                // Retain the owner's seven-tap admin gesture and the header geometry,
                // but render no visible brand label on the direct Android home.
                Box(Modifier.weight(1f).height(48.dp)
                    .clickable(interactionSource = remember { MutableInteractionSource() },
                        indication = null, onClick = callbacks.onBrandTap)
                    .semantics { contentDescription = "Обходус" })
                val gearInteraction = remember { MutableInteractionSource() }
                val gearPressed = gearInteraction.collectIsPressedAsState()
                Box(Modifier.size(if(routes!=null)PearlHomeTokens372.TouchDp.dp else 56.dp).clickable(
                    interactionSource = gearInteraction, indication = null,
                    role = androidx.compose.ui.semantics.Role.Button, onClick = callbacks.onSettingsClick),
                    contentAlignment = Alignment.Center) {
                    if(routes!=null) {
                        val darkGear372=scheme.background.luminance()<.40f
                        val gearInk372=if(darkGear372)Color(0xFFE5EEE9) else Color(0xFF263C4A)
                        Box(Modifier.size(PearlHomeTokens372.GearVisualDp.dp).clip(CircleShape)
                            .background(Brush.verticalGradient(if(darkGear372)listOf(
                                Color(0xFF354854).copy(alpha=.90f),Color(0xFF263C4A).copy(alpha=.82f)) else listOf(
                                Color.White.copy(alpha=.88f),Color(0xFFF6FAF4).copy(alpha=.70f))))
                            .border(PearlHomeTokens372.OutlineDp.dp,Color.White.copy(alpha=if(darkGear372).36f else .88f),CircleShape),contentAlignment=Alignment.Center) {
                            Icon(ObhodusPdfIcons.Settings,stringResource(Res.string.settings_title),
                                tint=gearInk372.copy(alpha=if(gearPressed.value).75f else 1f),modifier=Modifier.size(24.dp))
                        }
                    } else Icon(ObhodusPdfIcons.Settings, stringResource(Res.string.settings_title),
                        tint=obhodusSettingsIconColor().let{if(gearPressed.value)it.copy(alpha=it.alpha*.75f)else it},modifier=Modifier.size(24.dp))
                }
            }
        },
        bottomBar = {
            Spacer(Modifier.fillMaxWidth().navigationBarsPadding().height(16.dp))
        }
    ) { padding ->
        if(routes!=null) {
            BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
                val artWidth=minOf(maxWidth,500.dp)
                val viewport=maxHeight
                // Scaffold already reserves 16dp above the navigation-bar inset.
                // The measured panel (including large text/optional notices) is
                // placed last; normal tall screens use all remaining height.
                Layout(modifier=Modifier.fillMaxWidth().verticalScroll(scrollState),content={
                    // Preserve existing art gesture hit region and measured CTA geometry.
                    // The actual scene is painted once behind the entire scaffold.
                    Box(Modifier.fillMaxWidth().reportHomeSettingsArtwork369(reportArtwork369))
                    val panelShape=RoundedCornerShape(PearlHomeTokens372.CardRadiusDp.dp)
                    val darkGlass372=scheme.background.luminance()<.40f
                    val panelInk=if(darkGlass372)Color(0xFFF2F5F2) else Color(0xFF202C25)
                    val statusInk372=if(darkGlass372)Color(0xFFC9D2CD) else Color(0xFF35463D)
                    val panelInset372=when {
                        artWidth>=PearlHomeTokens372.WideWidthDp.dp->PearlHomeTokens372.WideGutterDp.dp
                        artWidth<PearlHomeTokens372.CompactWidthDp.dp->PearlHomeTokens372.CompactGutterDp.dp
                        else->PearlHomeTokens372.SettingsGutterDp.dp
                    }
                    val cardBounds37=remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
                    Box(Modifier.widthIn(max=500.dp).fillMaxWidth().padding(horizontal=panelInset372)
                        .clip(panelShape).capturePortalBounds37(cardBounds37)) {
                        if(portal37!=null) PortalFrost37(portal37,fullPortalBounds37,cardBounds37,Modifier.matchParentSize())
                        Layout(modifier=Modifier.fillMaxWidth()
                            .background(Brush.verticalGradient(if(darkGlass372)listOf(
                                Color(0xFF28363B).copy(alpha=.76f),Color(0xFF202D31).copy(alpha=.84f)) else listOf(
                                Color.White.copy(alpha=.78f),Color(0xFFF7FBF3).copy(alpha=.69f),Color(0xFFF8FCF6).copy(alpha=.61f))))
                            .border(PearlHomeTokens372.OutlineDp.dp,Brush.verticalGradient(if(darkGlass372)listOf(Color.White.copy(alpha=.36f),Color.White.copy(alpha=.12f))
                                else listOf(Color.White.copy(alpha=.98f),Color.White.copy(alpha=.78f))),panelShape)
                            .padding(PearlHomeTokens372.InnerInsetDp.dp),content={
                            val rtcConfigured=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
                            HomeRoutes362(routes,rtcConfigured,blocked,
                                onConfigureRtc=routes.onConfigureWifi,onRouteStart={},raisedGlass372=true)
                            val routeName372=when(adaptive369?.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->null}
                            val statusLine372=when {
                                failed->"Ошибка"+(routeName372?.let{" · $it"}?:"")
                                adaptive369?.action==AdaptiveAction369.NoNetwork->"Проверьте Wi-Fi или LTE"
                                connected->panelTechnical371
                                adaptive369?.action==AdaptiveAction369.Configure->if(adaptive369?.route==AdaptiveRoute369.Wifi)"Нужен профиль Wi-Fi" else "Нужен сервер LTE"
                                else->technical+(routeName372?.let{" · $it"}?:"")
                            }
                            val statusHeight372=PearlHomeTokens372.TouchDp.dp*maxOf(1f,LocalDensity.current.fontScale)
                            val statusStyle372=MaterialTheme.typography.bodyMedium.copy(fontWeight=FontWeight.Medium)
                            Row(Modifier.fillMaxWidth().heightIn(min=statusHeight372),verticalAlignment=Alignment.CenterVertically,
                                horizontalArrangement=Arrangement.spacedBy(PearlHomeTokens372.SmallGapDp.dp)) {
                                Box(Modifier.size(PearlHomeTokens372.DotDp.dp).clip(CircleShape)
                                    .background(if(connected)Color(if(darkGlass372)0xFFA8C991 else 0xFF91B779) else statusInk372.copy(alpha=.48f)))
                                Text(statusLine372,modifier=Modifier.weight(1f).alignByBaseline().heightIn(min=PearlHomeTokens372.TouchDp.dp)
                                    .then(if(connected&&detailsAvailable371)Modifier.clickable(onClick={details=true})
                                        .semantics{contentDescription="Подробности"} else Modifier)
                                    .wrapContentHeight(Alignment.CenterVertically),
                                    style=statusStyle372,color=panelInk)
                                if(connected) SessionTime37(chrome.statusValue, routes.elapsed37, Modifier.alignByBaseline(),
                                    statusStyle372.copy(fontFeatureSettings="tnum"),statusInk372)
                                else if(detailsAvailable371) TextButton(onClick={details=true},
                                    contentPadding=androidx.compose.foundation.layout.PaddingValues(horizontal=4.dp),
                                    modifier=Modifier.heightIn(min=PearlHomeTokens372.TouchDp.dp)) {
                                    Text(stringResource(Res.string.obhodus_pdf_details),color=panelInk,
                                        style=MaterialTheme.typography.labelLarge)
                                }
                            }
                        }) { cardChildren,cardConstraints ->
                            check(cardChildren.size==2)
                            val width=cardConstraints.maxWidth
                            val childConstraints=Constraints(minWidth=width,maxWidth=width)
                            val primary=cardChildren[0].measure(childConstraints)
                            val state=cardChildren[1].measure(childConstraints)
                            val gap=PearlHomeTokens372.SmallGapDp.dp.roundToPx()
                            layout(width,primary.height+gap+state.height,
                                alignmentLines=mapOf(PrimaryCenterAlignment372 to primary.height/2)) {
                                primary.placeRelative(0,0)
                                state.placeRelative(0,primary.height+gap)
                            }
                        }
                    }
                }) { measurables,constraints ->
                    check(measurables.size==2)
                    val w=minOf(constraints.maxWidth,artWidth.roundToPx())
                    val natural=Constraints(maxWidth=w)
                    val panel=measurables[1].measure(natural)
                    val ideal=(w*PhotoHeightPerWidth369).toInt().coerceAtLeast(1)
                    val measuredCenter372=panel[PrimaryCenterAlignment372]
                    val primaryCenter372=if(measuredCenter372==AlignmentLine.Unspecified)panel.height/3 else measuredCenter372.coerceIn(0,panel.height)
                    val geometry=raisedHomeGeometry372(viewport.roundToPx(),ideal,panel.height,primaryCenter372,
                        25.dp.roundToPx(),padding.calculateTopPadding().roundToPx(),padding.calculateBottomPadding().roundToPx())
                    val art=measurables[0].measure(Constraints.fixed(w,geometry.artHeight))
                    layout(constraints.maxWidth,geometry.totalHeight){
                        art.placeRelative((constraints.maxWidth-art.width)/2,0)
                        panel.placeRelative((constraints.maxWidth-panel.width)/2,geometry.panelY)
                    }
                }
            }
        } else {
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
            val artSize = (maxWidth * .52f).coerceIn(132.dp, 228.dp)
            val originalTop = (maxHeight * .14f).coerceIn(12.dp, 88.dp)
            val originalStatusMin = (maxHeight * .19f).coerceIn(104.dp, 146.dp)
            // Move artwork and status together; reserve timer space on compact
            // screens. Transfer space from the old status reserve, not the button.
            val statusShift = (maxHeight * .035f).coerceIn(0.dp, 20.dp)
                .coerceAtMost((originalStatusMin - 104.dp).coerceAtLeast(0.dp))
            val top = originalTop + statusShift
            val statusMinHeight = originalStatusMin - statusShift
            Column(Modifier.fillMaxWidth().verticalScroll(scrollState)
                .padding(start = 20.dp, end = 20.dp, top = top, bottom = 16.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                val artworkModifier = Modifier.size(artSize)
                    .semantics { stateDescription = technical }
                    .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null,
                        enabled = !blocked && routes==null, onClickLabel = displayLabel, role = Role.Button, onClick = onPrimaryAction)
                if (empty) Image(painterResource(Res.drawable.obhodus_setup_art), contentDescription = null,
                    modifier = artworkModifier, contentScale = ContentScale.Fit)
                else ObhodusArtwork(phase = phase, session = motionSession, revision = motionRevision, autoMotion = routes!=null,
                    modifier = artworkModifier)
                Spacer(Modifier.height(20.dp))
                Column(Modifier.fillMaxWidth().heightIn(min = statusMinHeight),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
                    style = MaterialTheme.typography.headlineMedium.copy(fontWeight = FontWeight.ExtraBold),
                    color = MaterialTheme.colorScheme.onSurface)
                if (connected) {
                    Spacer(Modifier.height(6.dp))
                    PdfConnectionTimer(chrome.statusValue)
                }
                if (failed) {
                    Spacer(Modifier.height(8.dp))
                    Text(stringResource(Res.string.obhodus_pdf_failure_caption), textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                } else HomeNotice(chrome, callbacks, below = true)
                if (blocked) Text(chrome.statusMeta(), textAlign = TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(12.dp))
                if(routes==null) FlowPowerButton(displayLabel, busy, connected, !blocked, onClick = onPrimaryAction)
                else {
                    val rtcConfigured=selected?.config?.let{it.kind==org.olcbox.app.net.LocationKind.Olcrtc&&it.isComplete()}==true
                    HomeRoutes362(routes,rtcConfigured,blocked,
                        onConfigureRtc=routes.onConfigureWifi,
                        onRouteStart={
                            motionSession.cancel()
                            lastMotion=motionSession.begin(lastMotion)
                            motionRevision++
                        })
                    // A legacy non-LTE connection or a standalone YouTube bridge may
                    // exist. It retains its original stop action, never mislabelled LTE.
                }
                if (failed) TextButton(onClick = { details = true }, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(stringResource(Res.string.obhodus_pdf_details),
                        color = MaterialTheme.colorScheme.onSurface,
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
                }
                chrome.secondaryAction?.takeIf{awg==null}?.let { secondary ->
                    TextButton(onClick = callbacks.onSecondaryActionClick, enabled = secondary.kind != PkActionKind.Blocked) {
                        Text(secondary.label.replaceFirstChar { it.titlecase() })
                    }
                }
            }
        }
        }
    }
    } // full-bleed background and scaffold
}

@Composable
private fun LegacyFlowHome(
    chrome: HomeChrome,
    board: HomeBoard,
    callbacks: HomeCallbacks,
    scrollState: ScrollState,
    snackbarHostState: SnackbarHostState,
    modifier: Modifier
) {
    val locations = remember(board.model.subscriptionGroups, board.model.customLocations) {
        board.model.subscriptionGroups.flatMap { it.locations } + board.model.customLocations
    }
    val scheme = MaterialTheme.colorScheme
    val selected = locations.firstOrNull { it.storageId == board.selectedLocationId }
    val serverScrollScope = rememberCoroutineScope()
    // A filter from the old board must not silently hide a server in this UI.
    LaunchedEffect(board.transportFilter) {
        if (board.transportFilter != null) callbacks.onFilterSelected(null)
    }
    val empty = locations.isEmpty()
    val choose = !empty && selected == null && !chrome.isActive && !chrome.isBusy
    val busy = chrome.action.kind == PkActionKind.Busy
    val blocked = !empty && chrome.action.kind == PkActionKind.Blocked
    val label = when {
        empty -> stringResource(Res.string.add_paste)
        choose -> stringResource(Res.string.flow_select_server)
        busy -> stringResource(Res.string.action_cancel)
        blocked -> chrome.action.label
        chrome.isActive -> stringResource(Res.string.flow_disconnect)
        else -> stringResource(Res.string.flow_connect)
    }
    val phase = obhodusPhase(chrome.isActive, chrome.isBusy,
        chrome.presentationStopping, chrome.presentationFailure)
    val status = if (empty) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.obhodus_on)
        ObhodusPhase.Connecting -> stringResource(Res.string.obhodus_starting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_stopping)
        ObhodusPhase.Failed -> stringResource(Res.string.obhodus_failed)
        ObhodusPhase.Disconnected -> stringResource(Res.string.obhodus_off)
    }
    val technical = if (empty) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.status_connected)
        ObhodusPhase.Connecting -> stringResource(Res.string.status_connecting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_technical_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_technical_stopping)
        else -> stringResource(Res.string.status_not_connected)
    }.replaceFirstChar { it.titlecase() }
    val connected = phase == ObhodusPhase.Connected
    val motionSession = remember { ObhodusMotionSession(phase) }
    var lastMotion by rememberSaveable { mutableStateOf(-1) }
    var motionRevision by remember { mutableStateOf(0) }

    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = scheme.surface,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            if (chrome.showAppSettingsButton) {
                // Keep V24 layout spacing without a separate gesture target.
                Spacer(Modifier.fillMaxWidth().navigationBarsPadding().height(48.dp))
            }
        },
        topBar = {
            Column(Modifier.pkTopBarsPadding()) {
                // Keep the approved dashboard geometry; only its chrome changes.
                Box(
                    Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp).height(44.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Обходус",
                        color = scheme.onSurfaceVariant,
                        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium),
                        maxLines = 1,
                        modifier = Modifier.clickable(onClick = callbacks.onBrandTap)
                    )
                }
            }
        }
    ) { padding ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding)) {
            val viewport = maxHeight
            val buttonSize = (maxWidth * 0.46f).coerceIn(132.dp, 184.dp)
            Box(
                Modifier.fillMaxSize().background(scheme.surface)
            )
            Column(
                Modifier.fillMaxWidth().verticalScroll(scrollState)
                    .heightIn(min = viewport).padding(horizontal = 22.dp, vertical = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = if (chrome.showAppSettingsButton) Arrangement.Center else Arrangement.SpaceBetween
            ) {
                if (!chrome.showAppSettingsButton) Spacer(Modifier.height(14.dp))
                Column(
                    Modifier.fillMaxWidth().widthIn(max = 440.dp).padding(vertical = 20.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    val onPrimaryAction: () -> Unit = {
                        if (empty) callbacks.onAddClick()
                        else if (choose) {
                            if (chrome.showAppSettingsButton) callbacks.onSettingsClick()
                            else serverScrollScope.launch { scrollState.animateScrollTo(scrollState.maxValue) }
                        } else {
                            if (!empty && !blocked && !busy &&
                                (phase == ObhodusPhase.Disconnected || phase == ObhodusPhase.Failed)) {
                                lastMotion = motionSession.begin(lastMotion)
                                motionRevision++
                            } else if (phase == ObhodusPhase.Connecting || phase == ObhodusPhase.Reconnecting) {
                                motionSession.cancel()
                                motionRevision++
                            }
                            callbacks.onActionClick()
                        }
                    }
                    val artworkModifier = Modifier.size(buttonSize + 22.dp)
                        .semantics { stateDescription = technical }
                        .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null,
                            enabled = !blocked, onClickLabel = label, role = Role.Button, onClick = onPrimaryAction)
                    if (empty) {
                        Image(painterResource(Res.drawable.obhodus_setup_art), contentDescription = null,
                            modifier = artworkModifier, contentScale = ContentScale.Fit)
                    } else {
                        ObhodusArtwork(phase = phase, session = motionSession, revision = motionRevision,
                            modifier = artworkModifier)
                    }
                    Spacer(Modifier.height(18.dp))
                    FlowSessionStatus(status, connected, chrome.statusValue,
                        failed = phase == ObhodusPhase.Failed)
                    Spacer(Modifier.height(16.dp))
                    FlowPowerButton(label, busy, connected, !blocked, onClick = onPrimaryAction)
                    if (blocked) {
                        Text(chrome.statusMeta(), style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant, textAlign = TextAlign.Center)
                    }
                    HomeNotice(chrome, callbacks, below = true)
                    chrome.secondaryAction?.let { secondary ->
                        TextButton(onClick = callbacks.onSecondaryActionClick, enabled = secondary.kind != PkActionKind.Blocked) {
                            Text(secondary.label.lowercase().replaceFirstChar { it.titlecase() })
                        }
                    }
                }
                if (!chrome.showAppSettingsButton) Column(Modifier.fillMaxWidth().widthIn(max = 440.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    if (!empty) {
                        if (locations.isNotEmpty()) {
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                locations.forEach { item ->
                                    key(item.storageId) {
                                        val chosen = item.storageId == board.selectedLocationId
                                        val shape = RoundedCornerShape(24.dp)
                                        val highlight = chosen && locations.size > 1
                                        Row(
                                            Modifier.fillMaxWidth().clip(shape)
                                                .background(if (highlight) scheme.primaryContainer else scheme.surfaceContainerLow)
                                                .border(1.dp, if (highlight) scheme.outlineVariant else scheme.outlineVariant, shape)
                                                .padding(start = 18.dp, end = 8.dp, top = 10.dp, bottom = 10.dp),
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Column(
                                                Modifier.weight(1f)
                                                    .then(if (chosen) Modifier else Modifier.clickable(role = Role.Button) {
                                                        callbacks.onLocationSelected(item.storageId)
                                                    })
                                                    .semantics { this.selected = chosen }
                                                    .padding(vertical = 5.dp)
                                            ) {
                                                Text(stringResource(Res.string.flow_server),
                                                    style = MaterialTheme.typography.labelMedium, color = scheme.onSurfaceVariant)
                                                Spacer(Modifier.height(5.dp))
                                                Text(locationDisplayParts(item).second,
                                                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Medium),
                                                    maxLines = 3, overflow = TextOverflow.Ellipsis, color = scheme.onSurface)
                                            }
                                            IconButton(
                                                onClick = { callbacks.onDeleteLocationClick(item.storageId) },
                                                modifier = Modifier.size(48.dp)
                                            ) {
                                                Box(
                                                    Modifier.size(36.dp).background(Color(0xFFFFEDE8), RoundedCornerShape(13.dp)),
                                                    contentAlignment = Alignment.Center
                                                ) {
                                                    Icon(org.olcbox.app.ui.icons.FlowSymbols.Delete,
                                                        contentDescription = stringResource(Res.string.remove_location_question),
                                                        tint = scheme.primary, modifier = Modifier.size(20.dp))
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                }
            }
        }
    }
}

/** Identical layout in every state, and timer reads isolated from the button. */
@Composable
private fun FlowSessionStatus(
    status: String, active: Boolean, value: () -> String, failed: Boolean
) {
    val scheme = MaterialTheme.colorScheme
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
            style = MaterialTheme.typography.headlineSmall.copy(fontWeight = FontWeight.SemiBold),
            color = if (failed) scheme.error else scheme.onSurface)
        // Reserve an identical text line in every phase. Only the timer changes.
        Spacer(Modifier.height(6.dp))
        Text(if (active) value() else " ", style = MaterialTheme.typography.titleMedium,
            color = scheme.onSurface, maxLines = 1)
    }
}

/** Constant angular velocity; only the small arc layer is animated. */
@Composable
private fun FlowConnectingGlyph() {
    val glyphColor = MaterialTheme.colorScheme.onPrimary
    val transition = rememberInfiniteTransition(label = "flow-connecting")
    val rotation = transition.animateFloat(
        initialValue = 0f, targetValue = 360f,
        animationSpec = infiniteRepeatable(tween(1050, easing = LinearEasing), RepeatMode.Restart),
        label = "flow-rotation"
    )
    Canvas(Modifier.size(48.dp).graphicsLayer { rotationZ = rotation.value }) {
        val inset = 3.dp.toPx()
        drawArc(glyphColor.copy(alpha = 0.88f), -90f, 255f, false, Offset(inset, inset),
            Size(size.width - inset * 2, size.height - inset * 2),
            style = Stroke(3.dp.toPx(), cap = StrokeCap.Round))
    }
}

@Composable
private fun FlowPowerButton(
    label: String, busy: Boolean, active: Boolean, enabled: Boolean, onClick: () -> Unit
) {
    val scheme = MaterialTheme.colorScheme
    val outlined = busy || active
    val background by animateColorAsState(
        targetValue = if (outlined) scheme.background else ObhodusLime,
        animationSpec = tween(220))
    val borderColor by animateColorAsState(
        targetValue = if (outlined) scheme.onSurface else ObhodusLime,
        animationSpec = tween(220))
    val ink by animateColorAsState(
        targetValue = if (outlined) scheme.onSurface else ObhodusInk,
        animationSpec = tween(220))
    var shownLabel by remember { mutableStateOf(label) }
    val labelAlpha = remember { Animatable(1f) }
    LaunchedEffect(label) {
        if (shownLabel != label) {
            labelAlpha.animateTo(0f, tween(60))
            shownLabel = label
        }
        labelAlpha.animateTo(1f, tween(120))
    }
    androidx.compose.material3.Button(
        onClick = onClick, enabled = enabled,
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
        shape = androidx.compose.foundation.shape.CircleShape, border = BorderStroke(2.dp, borderColor),
        elevation = null,
        colors = androidx.compose.material3.ButtonDefaults.buttonColors(containerColor = background, contentColor = ink)
    ) {
        // One label, one baseline, constant full-width slot. No overlapping labels
        // or relayout between two different text widths during the transition.
        Box(Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = label },
            contentAlignment = Alignment.Center) {
            Text(shownLabel.replaceFirstChar { it.titlecase() },
                modifier = Modifier.fillMaxWidth().graphicsLayer { alpha = labelAlpha.value },
                textAlign = TextAlign.Center,
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold))
        }
    }
}

/**
 * Whether a screen this tall, read at this text size, has room for the pinned
 * head and still shows a list under it.
 *
 * The head is the status strip, the heading and the filter chips: about two
 * hundred points at the default text size, growing with the text. What counts is
 * the height measured in the reader's own text — a tall phone at twice the size
 * is a short phone — so the height is divided by the scale before it is compared.
 * On the phone this was reported from, the pinned head and the button left the
 * list one card.
 */
internal fun headStaysPinned(height: Dp, fontScale: Float): Boolean =
    height / fontScale.coerceAtLeast(0.5f) >= PINNED_HEAD_LEAST_HEIGHT

/**
 * A 4.7-inch iPhone at the default text size keeps its head, with two and a half
 * cards under it; anything shorter in its own text does not.
 */
internal val PINNED_HEAD_LEAST_HEIGHT = 620.dp

/**
 * The board's own column, with pull-to-refresh over it.
 *
 * One function so the phone layout and the wide layout's left pane cannot drift
 * apart — they are the same list, at two widths.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun HomeBoardColumn(
    board: HomeBoard,
    callbacks: HomeCallbacks,
    scrollState: ScrollState,
    modifier: Modifier = Modifier,
    /** The status strip and the board's head, where they scroll with the list rather than over it. */
    head: (@Composable () -> Unit)? = null
) {
    // Pull down on the list to fetch the server lists again. It was reachable
    // only from a menu item inside the "+" sheet, which is not where anyone
    // looks for it on a list of servers.
    PullToRefreshBox(
        isRefreshing = board.isRefreshingSubscriptions,
        onRefresh = callbacks.onPullToRefresh,
        modifier = modifier
    ) {
        Column(modifier = Modifier.fillMaxSize().verticalScroll(scrollState)) {
            // Outside the board's own margins: the head carries its own, and its
            // rule runs the width of the screen.
            head?.invoke()
            Column(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Spacer(Modifier.height(14.dp))
                HomeRoomBoard(board, callbacks)
                Spacer(Modifier.height(20.dp))
            }
        }
    }
}

/** Wide enough for a board and a room side by side. An iPad in either rotation. */
private val TWO_PANE_BREAKPOINT = 720.dp

/** The board earns the larger share: it is the thing being read. */
private const val BOARD_PANE_WEIGHT = 1.25f
private const val DETAIL_PANE_WEIGHT = 1f

/** The brand and its buttons: the band that is pinned on every screen. */
@Composable
private fun HomeHeader(chrome: HomeChrome, callbacks: HomeCallbacks, showAdd: Boolean) {
    PkHeaderRow(
        tag = "",
        onBrandTap = callbacks.onBrandTap,
        glassActions = LocalVpnFlowDashboard.current,
        actions = buildList {
            if (!LocalVpnFlowDashboard.current) add(
                PkHeaderAction(
                    icon = PkIcons.History,
                    label = stringResource(Res.string.settings_diagnostics),
                    onClick = callbacks.onDiagnosticsClick
                )
            )
            if (chrome.showLock) {
                add(
                    PkHeaderAction(
                        icon = Icons.Outlined.Lock,
                        label = stringResource(Res.string.lock_admin),
                        onClick = callbacks.onLockClick
                    )
                )
            }
            if (chrome.showSplitTunnelingButton) {
                add(
                    PkHeaderAction(
                        icon = PkIcons.Shield,
                        label = stringResource(Res.string.split_tunneling),
                        onClick = callbacks.onSplitTunnelingClick
                    )
                )
            }
            if (showAdd) add(
                PkHeaderAction(
                    icon = Icons.Outlined.Add,
                    label = stringResource(if (LocalVpnFlowDashboard.current) Res.string.add_paste else Res.string.add_connection),
                    onClick = callbacks.onAddClick,
                    strong = true
                )
            )
            if (chrome.showAppSettingsButton) {
                add(
                    PkHeaderAction(
                        icon = Icons.Outlined.Settings,
                        label = stringResource(Res.string.app_settings),
                        onClick = callbacks.onSettingsClick
                    )
                )
            }
        }
    )
}

/** The status strip, and under it whatever has gone wrong. */
@Composable
private fun HomeStatus(chrome: HomeChrome, callbacks: HomeCallbacks, withNotice: Boolean = true) {
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        PkStatusStrip(
            label = chrome.statusLabel,
            isActive = chrome.isActive,
            isBusy = chrome.isBusy,
            meta = chrome.statusMeta,
            value = chrome.statusValue,
            traffic = chrome.traffic
        )
        if (withNotice) {
            chrome.notice?.let { notice ->
                Spacer(Modifier.height(11.dp))
                RelayNotice(
                    text = notice,
                    onDismiss = callbacks.onDismissNotice.takeIf { chrome.noticeDismissible }
                )
            }
        }
        Spacer(Modifier.height(12.dp))
    }
}

/** The notice alone, for the screen whose status strip is not pinned. */
@Composable
private fun HomeNotice(chrome: HomeChrome, callbacks: HomeCallbacks, below: Boolean) {
    val notice = chrome.notice ?: return
    Column(modifier = Modifier.padding(horizontal = 16.dp)) {
        if (below) Spacer(Modifier.height(11.dp))
        RelayNotice(
            text = notice,
            onDismiss = callbacks.onDismissNotice.takeIf { chrome.noticeDismissible }
        )
        Spacer(Modifier.height(12.dp))
    }
}

@Composable
private fun HomeBoardHead(
    chrome: HomeChrome,
    board: HomeBoard,
    callbacks: HomeCallbacks,
    twoPane: Boolean
) {
    // The head sits over the board, so on two panes it is only as wide as the
    // board is — a heading centred over a room detail it does not describe is
    // the stretched-phone problem in miniature.
    PkBoardHead(
        heading = chrome.heading,
        sortLabel = chrome.sortLabel,
        onSortClick = callbacks.onSortClick,
        showSort = !board.model.isEmpty,
        modifier = if (twoPane) {
            Modifier.fillMaxWidth(BOARD_PANE_WEIGHT / (BOARD_PANE_WEIGHT + DETAIL_PANE_WEIGHT))
        } else {
            Modifier
        },
        chips = if (board.model.showChips) {
            {
                BoardFilterChips(
                    model = board.model,
                    activeFilterKey = board.transportFilter,
                    onFilterSelected = callbacks.onFilterSelected
                )
            }
        } else {
            null
        }
    )
    PkHairline()
}

@Composable
private fun HomeRoomBoard(board: HomeBoard, callbacks: HomeCallbacks) {
    RoomBoard(
        model = board.model,
        selectedLocationId = board.selectedLocationId,
        isConnected = board.isConnected,
        pingsState = board.pingsState,
        pingsStale = board.pingsStale,
        olcrtcSlots = board.olcrtcSlots,
        occupancyHistory = board.occupancyHistory,
        revokedKeys = board.revokedKeys,
        canPing = callbacks.canPing,
        collapsible = board.collapsible,
        showSettings = board.showSettings,
        showCustomLocation = board.showCustomLocation,
        showGetSubscription = board.showGetSubscription,
        refreshingSubscriptionUrl = board.refreshingSubscriptionUrl,
        lowestSubscriptionUrls = board.lowestSubscriptionUrls,
        foldedSubscriptionUrls = board.foldedSubscriptionUrls,
        onLocationSelected = callbacks.onLocationSelected,
        onLowestSelected = callbacks.onLowestSelected,
        onFoldToggle = callbacks.onFoldToggle,
        onPinToggle = callbacks.onPinToggle,
        onLocationSettingsClick = callbacks.onLocationSettingsClick,
        onMeasure = callbacks.onMeasure,
        onRefreshSubscriptionClick = callbacks.onRefreshSubscriptionClick,
        onDeleteLocationClick = callbacks.onDeleteLocationClick,
        onDeleteSubscriptionClick = callbacks.onDeleteSubscriptionClick,
        onOpenUrl = callbacks.onOpenUrl,
        onAddSubscriptionClick = callbacks.onAddClick,
        onAddLocationClick = callbacks.onAddLocationClick,
        onGetSubscriptionClick = callbacks.onGetSubscriptionClick
    )
}

internal val LocalObhodusHaptic = compositionLocalOf<(ObhodusPhase) -> Unit> { {} }

@Composable
private fun PdfConnectionTimer(value: () -> String) {
    Text(value(), color = MaterialTheme.colorScheme.onSurfaceVariant,
        style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Medium))
}

internal data class AwgHomeControlLab(val phase:ObhodusPhase,val subtitle:String,val actionLabel:String,val onStop:()->Unit)
internal val LocalAwgHomeControlLab=compositionLocalOf<AwgHomeControlLab?>{null}

internal data class HomeRoute362(val phase:ObhodusPhase,val available:Boolean,val onAction:()->Unit)
internal data class HomeRoutesState362(val lte:HomeRoute362,val wifi:HomeRoute362,val wifiProfile:Boolean?,val onConfigureWifi:()->Unit,val onStopOwned:()->Unit,val servicePhase:ObhodusPhase,val systemManaged:Boolean,val elapsed37:()->Long? = {null})
internal val LocalHomeRoutes362=compositionLocalOf<HomeRoutesState362?>{null}

private fun HomeRoutesState362.choice369(rtcConfigured:Boolean):AdaptiveChoice369 {
    val effective=when {
        wifi.available&&!lte.available->AdaptiveRoute369.Wifi
        lte.available&&!wifi.available->AdaptiveRoute369.Lte
        else->null
    }
    return adaptiveChoice369(wifi.phase,lte.phase,servicePhase,effective,wifiProfile,rtcConfigured)
}

@Composable
private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit,raisedGlass372:Boolean=false){
    // Same globally confirmed choice drives CTA, timer, artwork and state.
    val choice=routes.choice369(rtcConfigured)
    val global=routes.servicePhase
    val routeName=when(choice.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->""}
    val label=if(routes.systemManaged)"Управляется системой"else if(blocked)"Комната заполнена"else when(choice.action){
        AdaptiveAction369.Start->if(raisedGlass372&&choice.failed) "Повторить" else "Разблокировать"
        AdaptiveAction369.Stop->"Отключить"
        AdaptiveAction369.Cancel->"Отмена"
        AdaptiveAction369.Configure->"Настроить $routeName"
        AdaptiveAction369.Wait->if(global==ObhodusPhase.Stopping||routes.wifi.phase==ObhodusPhase.Stopping||routes.lte.phase==ObhodusPhase.Stopping)"Отключаем…"else"Проверяем настройки…"
        AdaptiveAction369.NoNetwork->"Нет доступной сети"
    }
    val subtitle=when {
        blocked->""
        choice.failed->"Не удалось подключиться"+(if(routeName.isNotEmpty())" · $routeName"else"")
        choice.active->""
        choice.action==AdaptiveAction369.Cancel->"Подключаем…"+(if(routeName.isNotEmpty())" · $routeName"else"")
        choice.action==AdaptiveAction369.Configure->if(choice.route==AdaptiveRoute369.Wifi)"Нужен профиль AmneziaWG"else"Нужен сервер LTE"
        choice.action==AdaptiveAction369.NoNetwork->"Подключитесь к доступной сети Wi-Fi или LTE"
        else->""
    }
    val enabled=!blocked&&choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
    val scheme=MaterialTheme.colorScheme
    val accent372=choice.active&&!blocked||(raisedGlass372&&enabled&&choice.action==AdaptiveAction369.Start)
    val tint=if(accent372){if(raisedGlass372)Color(0xFF35451E)else ObhodusInk} else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(accent372)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    val shape=RoundedCornerShape(if(raisedGlass372)PearlHomeTokens372.ActionRadiusDp.dp else 22.dp)
    Column(Modifier.fillMaxWidth().heightIn(min=if(raisedGlass372)PearlHomeTokens372.PrimaryHeightDp.dp else 64.dp).clip(shape).background(container)
        .border(if(raisedGlass372)PearlHomeTokens372.OutlineDp.dp else 1.dp,if(accent372)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)
        .semantics{contentDescription=label;stateDescription=if(raisedGlass372) "" else subtitle}
        .rejectPrimaryDrags371(enabled)
        .clickable(enabled=enabled,role=Role.Button,onClickLabel=label,onClick={
            when(choice.action){
                AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()
                AdaptiveAction369.Start->{onRouteStart();if(choice.route==AdaptiveRoute369.Wifi)routes.wifi.onAction()else routes.lte.onAction()}
                AdaptiveAction369.Configure->if(choice.route==AdaptiveRoute369.Wifi)routes.onConfigureWifi()else onConfigureRtc()
                else->Unit
            }
        }).padding(horizontal=if(raisedGlass372)PearlHomeTokens372.InnerInsetDp.dp else 14.dp,
            vertical=if(raisedGlass372)PearlHomeTokens372.SmallGapDp.dp else 10.dp),
        horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
        Text(label,style=MaterialTheme.typography.titleLarge.copy(fontWeight=FontWeight.Bold),color=tint,textAlign=TextAlign.Center)
        if(!raisedGlass372&&subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active&&!blocked)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)
    }
}
