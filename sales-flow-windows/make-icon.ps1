# Draw the same 36-unit mark as the panel SVG for the Windows shell.
Add-Type -AssemblyName System.Drawing
$target = [System.IO.BinaryWriter]::new([System.IO.File]::Create("$PSScriptRoot\SalesFlow.ico"))
try {
    $sizes = @(16,24,32,48,64,128,256)
    $images = @()
    $offset = 6 + 16 * $sizes.Count
    $target.Write([uint16]0)
    $target.Write([uint16]1)
    $target.Write([uint16]$sizes.Count)
    foreach ($n in $sizes) {
        $bitmap = [Drawing.Bitmap]::new($n,$n)
        $canvas = [Drawing.Graphics]::FromImage($bitmap)
        $canvas.SmoothingMode = 'AntiAlias'
        $canvas.ScaleTransform(($n/36.0),($n/36.0))
        $path = [Drawing.Drawing2D.GraphicsPath]::new()
        $path.AddArc(0,0,22,22,180,90)
        $path.AddArc(14,0,22,22,270,90)
        $path.AddArc(14,14,22,22,0,90)
        $path.AddArc(0,14,22,22,90,90)
        $path.CloseFigure()
        $brush = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(249,115,22))
        $canvas.FillPath($brush, $path)
        $pen = [Drawing.Pen]::new([Drawing.Color]::White,3.3)
        $pen.StartCap = 'Round'
        $pen.EndCap = 'Round'
        $pen.LineJoin = 'Round'
        $canvas.DrawLines($pen,[Drawing.Point[]]@([Drawing.Point]::new(9,24),[Drawing.Point]::new(14,16),[Drawing.Point]::new(19,20),[Drawing.Point]::new(27,9)))
        $canvas.DrawLines($pen,[Drawing.Point[]]@([Drawing.Point]::new(20,9),[Drawing.Point]::new(27,9),[Drawing.Point]::new(27,16)))
        $mem = [IO.MemoryStream]::new()
        $bitmap.Save($mem,[Drawing.Imaging.ImageFormat]::Png)
        $bytes = $mem.ToArray()
        $images += ,$bytes
        $target.Write([byte]($n % 256))
        $target.Write([byte]($n % 256))
        $target.Write([uint16]0)
        $target.Write([uint16]1)
        $target.Write([uint16]32)
        $target.Write([uint32]$bytes.Length)
        $target.Write([uint32]$offset)
        $offset += $bytes.Length
        foreach ($o in @($brush,$pen,$path,$canvas,$bitmap,$mem)) {$o.Dispose()}
    }
    foreach ($image in $images) { $target.Write([byte[]]$image) }
} finally { $target.Dispose() }
