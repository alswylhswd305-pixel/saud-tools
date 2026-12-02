param([string]$name,[int]$full=0)
Add-Type -Namespace W -Name D -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
if($full){[W.D]::SetProcessDPIAware()|Out-Null}
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height
$g=[System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size)
$fmt=[System.Drawing.Imaging.ImageFormat]::Png; if($name -like '*.jpg'){$fmt=[System.Drawing.Imaging.ImageFormat]::Jpeg}
$bmp.Save($name,$fmt); "$name $($b.Width)x$($b.Height) $(Get-Date -f HH:mm:ss)"
