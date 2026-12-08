param([string]$DeckPath = "$PSScriptRoot/NeuroRoute_Master_Presentation.pptx", [string]$OutputDir = "$PSScriptRoot/rendered", [string]$PdfPath = "$PSScriptRoot/NeuroRoute_Master_Presentation.pdf")
$ErrorActionPreference = 'Stop'
$pptApp = $null
$deck = $null
try {
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
    $pptApp = New-Object -ComObject PowerPoint.Application
    $deck = $pptApp.Presentations.Open((Resolve-Path -LiteralPath $DeckPath).Path, -1, 0, 0)
    $deck.SaveAs($PdfPath, 32)
    $records = @()
    foreach ($slide in $deck.Slides) {
        $pngPath = Join-Path $OutputDir ('slide_{0:D2}.png' -f $slide.SlideIndex)
        $slide.Export($pngPath, 'PNG', 1920, 1080)
        $shapeInfo = @()
        foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1) {
                $shapeInfo += [pscustomobject]@{
                    name = $shape.Name
                    text = $shape.TextFrame.TextRange.Text
                    left = $shape.Left
                    top = $shape.Top
                    width = $shape.Width
                    height = $shape.Height
                    bound_width = $shape.TextFrame2.TextRange.BoundWidth
                    bound_height = $shape.TextFrame2.TextRange.BoundHeight
                }
            }
        }
        $records += [pscustomobject]@{slide=$slide.SlideIndex; shapes=$shapeInfo}
    }
    $records | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $PSScriptRoot '.build/powerpoint-geometry.json')
    Write-Output ('Opened in PowerPoint, exported PDF and rendered ' + $deck.Slides.Count + ' slides at 1920x1080.')
} finally {
    if ($null -ne $deck) { $deck.Close(); [Runtime.InteropServices.Marshal]::ReleaseComObject($deck) | Out-Null }
    if ($null -ne $pptApp) { $pptApp.Quit(); [Runtime.InteropServices.Marshal]::ReleaseComObject($pptApp) | Out-Null }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
