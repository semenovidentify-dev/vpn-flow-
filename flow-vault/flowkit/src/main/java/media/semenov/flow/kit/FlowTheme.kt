package media.semenov.flow.kit

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

val FlowOrange = Color(0xFFF97316)

@Composable
fun FlowTheme(content: @Composable () -> Unit) {
    val colors = if (isSystemInDarkTheme())
        darkColorScheme(primary = FlowOrange, background = Color(0xFF0B0B0C), surface = Color(0xFF18181B), surfaceContainerHighest = Color(0xFF18181B))
    else lightColorScheme(primary = FlowOrange, background = Color(0xFFF4F4F5), surface = Color.White, surfaceContainerHighest = Color.White)
    MaterialTheme(colorScheme = colors, shapes = Shapes(medium = RoundedCornerShape(24.dp)), content = content)
}
