$iso='C:/Users/souds/OneDrive/Desktop/Dynasty Warriors - Strikeforce (USA) (EnFr)/Dynasty Warriors - Strikeforce (USA) (En,Fr).iso'
$d='C:\Users\souds\Documents\Codex\ps3recomp-v020-test'
$img=Mount-DiskImage -ImagePath $iso -Access ReadOnly -PassThru; $L=($img|Get-Volume).DriveLetter
"mounted $L" | Out-File "$d\logs\10_copy_status.txt"
robocopy "${L}:\" "$d\vfs\dev_bdvd" /E /COPY:DT /R:1 /W:1 /NP /NFL /NDL /LOG:"$d\logs\10_robocopy.log"
"robocopy exit=$LASTEXITCODE" | Out-File "$d\logs\10_copy_status.txt" -Append
Dismount-DiskImage -ImagePath $iso | Out-Null
"dismounted; DONE" | Out-File "$d\logs\10_copy_status.txt" -Append
