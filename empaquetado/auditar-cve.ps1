# Auditoría OPCIONAL de vulnerabilidades (CVE) de los lockfiles (RF-E21b): equivalente de auditar-cve.sh.
# Necesita red. Solo lee los lockfiles; no los modifica ni instala sus paquetes. Informe en build\registros\.
#
# Uso: empaquetado\auditar-cve.ps1 [-Estricto] [-Registro <archivo>]
#   -Estricto  falla si no se puede auditar o hay una vulnerabilidad con versión corregida.
#   -Registro  añade la salida a un registro ya iniciado (lo usa calidad.ps1).
# También se activa desde calidad.ps1 con $env:PROXLAUNCH_AUDITAR_CVE = '1' (o 'estricto').
[CmdletBinding()]
param([switch]$Estricto, [string]$Registro = '')

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'comun\lib.ps1')
$script:NombreScript = 'auditar-cve'

Invoke-Principal {
    Set-Location $script:Raiz
    if ($Registro) { $script:Registro = $Registro } else { Initialize-Registro 'auditar-cve' }
    if ($env:PROXLAUNCH_LAB) {
        throw 'la variable de laboratorio está definida; estos scripts no corren pruebas de laboratorio (RF-E33)'
    }
    Test-Entorno

    $venv = Join-Path $script:Raiz 'build\venv-auditoria'
    $py = $null
    $herramientas = $true
    try {
        [void](Get-PythonBuild)
    } catch {
        if ($Estricto) { throw }
        $herramientas = $false
        Write-Msg "AVISO: auditoría de CVE omitida: falta preparar las herramientas (empaquetado\windows\preparar-build.ps1): $($_.Exception.Message)"
    }
    if ($herramientas) { try {
        $py = New-EntornoPython -Carpeta $venv -Lockfiles @('empaquetado\auditoria\windows.txt')
    } catch {
        if ($Estricto) { throw }
        Write-Msg "AVISO: auditoría de CVE omitida: no se pudo instalar pip-audit (¿sin red?): $($_.Exception.Message)"
    } }
    if ($py) {
        $argumentos = @('-I', '-X', 'utf8', 'empaquetado\comun\auditar_cve.py',
            '--registros', (Join-Path $script:Raiz 'build\registros'))
        if ($Estricto) { $argumentos += '--estricto' }
        foreach ($n in @('ejecucion', 'construccion', 'calidad')) {
            $argumentos += "empaquetado\requisitos\windows-$n.txt"
        }
        Invoke-Nativo -Ejecutable $py -Argumentos $argumentos
    }
}
# Invoke-Principal ya sale con 1 ante un error; aquí se fija el 0 para quien llame al script con `&`.
exit 0
