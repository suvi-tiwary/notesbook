param(
    [Parameter(Mandatory=$true)]
    [string]$ImagePath
)

Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

$resolved = (Resolve-Path $ImagePath).Path
$ocrInputPath = $resolved
$tempUpscaled = $null

try {
    # Upscale small or low-resolution screenshots with high-quality bicubic filtering for sharp OCR
    $srcImg = [System.Drawing.Image]::FromFile($resolved)
    try {
        if ($srcImg.Width -lt 1600 -and $srcImg.Width -gt 0 -and $srcImg.Height -gt 0) {
            $scale = [Math]::Min(2.5, 1800.0 / [double]$srcImg.Width)
            $newW = [int][Math]::Round($srcImg.Width * $scale)
            $newH = [int][Math]::Round($srcImg.Height * $scale)
            $bmp = New-Object System.Drawing.Bitmap($newW, $newH)
            $gfx = [System.Drawing.Graphics]::FromImage($bmp)
            $gfx.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $gfx.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $gfx.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $gfx.DrawImage($srcImg, 0, 0, $newW, $newH)
            $gfx.Dispose()

            $tempUpscaled = [System.IO.Path]::Combine(
                [System.IO.Path]::GetTempPath(),
                "ocr_up_" + [System.Guid]::NewGuid().ToString("N") + ".png"
            )
            $bmp.Save($tempUpscaled, [System.Drawing.Imaging.ImageFormat]::Png)
            $bmp.Dispose()
            $ocrInputPath = $tempUpscaled
        }
    } finally {
        $srcImg.Dispose()
    }

    $fs = [System.IO.File]::OpenRead($ocrInputPath)
    try {
        $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs)
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
        if (-not $engine) {
            $lang = [Windows.Globalization.Language]::new("en-US")
            $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
        }

        $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        foreach ($line in $result.Lines) {
            Write-Output $line.Text
        }
    } finally {
        $fs.Dispose()
    }
} finally {
    if ($tempUpscaled -and (Test-Path $tempUpscaled)) {
        Remove-Item $tempUpscaled -Force -ErrorAction SilentlyContinue
    }
}
