param([int]$Index)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime] > $null
[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] > $null
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1
}
$load = $methods | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }
$render = $methods | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' }
$source = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
$writer = [IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($source)
[Console]::OpenStandardInput().CopyTo($writer)
$writer.Flush()
$source.Seek(0)
$operation = [Windows.Data.Pdf.PdfDocument]::LoadFromStreamAsync($source)
$pdf = $load.MakeGenericMethod([Windows.Data.Pdf.PdfDocument]).Invoke($null,@($operation)).GetAwaiter().GetResult()
$page = $pdf.GetPage($Index)
$options = [Windows.Data.Pdf.PdfPageRenderOptions,Windows.Data.Pdf,ContentType=WindowsRuntime]::new()
$scale = 2400 / [Math]::Max($page.Size.Width,$page.Size.Height)
$options.DestinationWidth = [Math]::Max(1,[int]($scale * $page.Size.Width))
$options.DestinationHeight = [Math]::Max(1,[int]($scale * $page.Size.Height))
$buffer = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
$action = $page.RenderToStreamAsync($buffer,$options)
$null = $render.Invoke($null,@($action)).GetAwaiter().GetResult()
$buffer.Seek(0)
[IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($buffer).CopyTo([Console]::OpenStandardOutput())
$page.Dispose()
