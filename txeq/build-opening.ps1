param([string]$Callsign='N6MUD',[string]$Version='W1.4',
 [string]$Destination="$PSScriptRoot\..\build\startup\IC-705\OpeningPicture")
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$source=[Drawing.Image]::FromFile("$PSScriptRoot\assets\ic705.jpg")
$screen=[Drawing.Bitmap]::new(480,272,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g=[Drawing.Graphics]::FromImage($screen)
function Draw-BootLabel([string]$Label,[int]$X,[int]$Y,[int]$Size,[string]$Color,[bool]$Right){
 do {
  $font=[Drawing.Font]::new('Segoe UI',$Size,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
  $width=$g.MeasureString($Label,$font).Width
  if($width -le 102){break}
  $font.Dispose()
  $Size--
  if($Size -lt 8){throw 'Startup label too long'}
 } while($true)
 if($Right){$X-=$width}
 $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($Color))
 $g.DrawString($Label,$font,$brush,[single]$X,[single]$Y)
 $brush.Dispose()
 $font.Dispose()
}
try {
 $g.Clear([Drawing.Color]::Black)
 $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
 $w=[int][Math]::Round(272*$source.Width/$source.Height)
 $g.DrawImage($source,[int]((480-$w)/2),0,$w,272)
 $screen.Save("$Destination\Outlaws.bmp",[Drawing.Imaging.ImageFormat]::Bmp)
 $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
 Draw-BootLabel $Callsign 8 6 22 '#F5F3EF' $false
 Draw-BootLabel "Ver. $Version" 471 10 15 '#D3CFCC' $true
 $screen.Save("$Destination\OutlawsID.bmp",[Drawing.Imaging.ImageFormat]::Bmp)
} finally {
 $g.Dispose()
 $screen.Dispose()
 $source.Dispose()
}
