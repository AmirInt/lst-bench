$LST_BENCH_HOME = Split-Path -Parent $MyInvocation.MyCommand.Path
$core = Join-Path $LST_BENCH_HOME 'core'
$classpath = "$core\target\*;$core\target\lib\*;$core\target\classes\*"

$process = Start-Process -FilePath java `
    -WorkingDirectory $core `
    -ArgumentList (@('-cp', $classpath, 'com.microsoft.lst_bench.Driver') + $args) `
    -NoNewWindow -Wait -PassThru

exit $process.ExitCode