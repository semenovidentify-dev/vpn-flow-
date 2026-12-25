package org.olcbox.app.ui.activities

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import org.olcbox.app.ui.theme.obhodusSettingsIconColor
import java.text.DateFormat
import java.util.Date

/**
 * Presentation only. No effects, observers, service starts, timers, probes,
 * jobs, WakeLocks, or animation loops. The two callbacks are invoked solely
 * by accessible user input. Controller state is never optimistically changed.
 */
@Composable
internal fun YoutubeExperimentSettingsCard353(
    binding: YoutubeExperimentSettingsBinding353,
    modifier: Modifier = Modifier,
) {
    val state = binding.state
    val scheme = MaterialTheme.colorScheme
    val secondary = scheme.onSurfaceVariant
    val applied = remember(state.validAppliedEpochMillis) {
        state.validAppliedEpochMillis?.let {
            DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(Date(it))
        }
    }

    Column(
        modifier.fillMaxWidth()
            .clip(RoundedCornerShape(20.dp))
            .background(scheme.surfaceContainerLow),
    ) {
        Row(
            Modifier.fillMaxWidth()
                .toggleable(
                    value = state.enabled,
                    enabled = state.toggleEnabled,
                    role = Role.Switch,
                    onValueChange = { next ->
                        if (state.toggleEnabled && next != state.enabled) binding.onEnabledChange(next)
                    },
                )
                .obhodusSettingsRowPadding345()
                .heightIn(min = 40.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            YoutubeSettingsBadge353()
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    YoutubeExperimentCopy353.title,
                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                    color = scheme.onSurface,
                )
                Text(
                    YoutubeExperimentCopy353.subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = secondary,
                )
                if (state.enabled || state.togglePending) {
                    Text(
                        YoutubeExperimentCopy353.mode(state),
                        style = MaterialTheme.typography.bodySmall,
                        color = secondary,
                    )
                }
            }
            Spacer(Modifier.width(8.dp))
            Box(Modifier.alpha(if (state.toggleEnabled) 1f else .38f)) {
                SmartConnectionSwitch334(state.enabled)
            }
        }

        Text(
            YoutubeExperimentCopy353.warning,
            modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 4.dp),
            style = MaterialTheme.typography.bodySmall,
            color = secondary,
        )

        Column(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, bottom = 14.dp)) {
            TextButton(
                enabled = state.updateEnabled,
                onClick = {
                    if (state.updateEnabled) binding.onUpdateStrategies()
                },
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Icon(Icons.Outlined.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(YoutubeExperimentCopy353.update)
            }
            if (state.strategyUpdate != YoutubeStrategyUpdateUi353.NotUpdated || applied != null) {
                Text(
                    YoutubeExperimentCopy353.strategy(state),
                    style = MaterialTheme.typography.bodySmall,
                    color = secondary,
                )
            }
            Text(
                "Последнее обновление: " + (applied ?: "ещё не было"),
                modifier = Modifier.padding(top = 2.dp),
                style = MaterialTheme.typography.bodySmall,
                color = secondary,
            )
            YoutubeExperimentCopy353.updateHint(state)?.let { hint ->
                Text(
                    hint,
                    modifier = Modifier.padding(top = 4.dp),
                    style = MaterialTheme.typography.bodySmall,
                    color = secondary,
                )
            }
        }
    }
}

/** Same 40dp leading footprint as the existing Smart connection row.
 * Neutral stroke icon, no downloaded image or continuously animated badge. */
@Composable
private fun YoutubeSettingsBadge353() {
    val color = obhodusSettingsIconColor()
    Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(24.dp)) {
            val stroke = 1.65.dp.toPx()
            val unit = size.width / 24f
            drawRoundRect(
                color = color,
                topLeft = Offset(2.5f * unit, 5f * unit),
                size = Size(19f * unit, 14f * unit),
                cornerRadius = CornerRadius(3.5f * unit),
                style = Stroke(width = stroke, join = StrokeJoin.Round),
            )
            val triangle = Path().apply {
                moveTo(10f * unit, 9f * unit)
                lineTo(15f * unit, 12f * unit)
                lineTo(10f * unit, 15f * unit)
                close()
            }
            drawPath(triangle, color)
        }
    }
}
