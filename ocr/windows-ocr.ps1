$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime

$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStreamWithContentType, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]

$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1

function Await-Result($operation, [Type]$type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult()
}

$languages = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages
$chinese = $languages | Where-Object { $_.LanguageTag -like 'zh*' } | Select-Object -First 1
$english = $languages | Where-Object { $_.LanguageTag -like 'en*' } | Select-Object -First 1
$selected = if ($env:MAOYAN_REPORT_OCR_BADGES -eq '1') { @($chinese) } else { @($chinese, $english) }
if (-not ($selected | Where-Object { $null -ne $_ })) {
    [Console]::WriteLine('{"error":"language"}')
    exit
}

function Read-Bitmap($bitmap, $language) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
    if ($null -eq $engine) { return }
    $result = Await-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $lines = @(
        foreach ($line in $result.Lines) {
            $words = @(
                foreach ($word in $line.Words) {
                    $box = $word.BoundingRect
                    [ordered]@{ text = $word.Text; x = $box.X; y = $box.Y; w = $box.Width; h = $box.Height }
                }
            )
            [ordered]@{ text = $line.Text; words = $words }
        }
    )
    [ordered]@{ language = $language.LanguageTag; angle = $result.TextAngle; lines = $lines }
}

$stream = $null
$bitmap = $null
try {
    $file = Await-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:MAOYAN_REPORT_OCR_IMAGE)) ([Windows.Storage.StorageFile])
    $stream = Await-Result ($file.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
    $decoder = Await-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $width = $decoder.PixelWidth
    $height = $decoder.PixelHeight
    $limit = [Windows.Media.Ocr.OcrEngine]::MaxImageDimension
    if ($width -gt $limit -or $height -gt $limit -or [long]$width * $height -gt 30000000) {
        [Console]::WriteLine('{"error":"dimensions"}')
        exit
    }
    $bitmap = Await-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $passes = @(
        foreach ($language in $selected) {
            if ($null -ne $language) { Read-Bitmap $bitmap $language }
        }
    )
    if (-not $passes.Count) {
        [Console]::WriteLine('{"error":"language"}')
        exit
    }
    [Console]::WriteLine((ConvertTo-Json -InputObject @{
        width = $width; height = $height; passes = $passes
    } -Depth 8 -Compress))
} catch {
    [Console]::WriteLine('{"error":"image"}')
    [Console]::Error.WriteLine($_.Exception.Message)
} finally {
    if ($null -ne $bitmap) { $bitmap.Dispose() }
    if ($null -ne $stream) { $stream.Dispose() }
}
