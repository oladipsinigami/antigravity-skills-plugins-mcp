param(
    [Parameter(Mandatory = $true)]
    [string]$TargetDir,

    [ValidateSet("esm", "umd", "npm")]
    [string]$Mode = "esm",

    [switch]$Init
)

$ErrorActionPreference = "Stop"

$resolvedTarget = [System.IO.Path]::GetFullPath($TargetDir)
if (-not (Test-Path $resolvedTarget)) {
    New-Item -ItemType Directory -Force -Path $resolvedTarget | Out-Null
}

if ($Mode -eq "npm") {
    $pkgJson = Join-Path $resolvedTarget "package.json"
    if (-not (Test-Path $pkgJson)) {
        if ($Init) {
            Push-Location $resolvedTarget
            try {
                & npm.cmd init -y | Out-Host
                if ($LASTEXITCODE -ne 0) { throw "npm.cmd init -y failed with exit code $LASTEXITCODE" }
            } finally {
                Pop-Location
            }
        } else {
            throw "No package.json found in '$resolvedTarget'. Pass -Init to initialize one, or use -Mode esm / -Mode umd."
        }
    }

    Push-Location $resolvedTarget
    try {
        & npm.cmd i animejs | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "npm.cmd i animejs failed with exit code $LASTEXITCODE" }
        Write-Output "=== INSTALLED ==="
        & npm.cmd list animejs --depth=0 | Out-Host
    } finally {
        Pop-Location
    }

    Write-Output ""
    Write-Output "Snippet:"
    Write-Output "  import { animate, createTimeline, createScope, stagger, spring, onScroll } from 'animejs';"
    exit 0
}

# Resolve global animejs bundle path
$globalRoot = "C:\Users\USER\AppData\Local\Programs\nodejs\node_modules"
$bundleName = "anime.$Mode.min.js"
$bundlePath = Join-Path $globalRoot "animejs\dist\bundles\$bundleName"

if (-not (Test-Path $bundlePath)) {
    $detectedRoot = (& npm.cmd root -g).Trim()
    if ($detectedRoot) {
        $bundlePath = Join-Path $detectedRoot "animejs\dist\bundles\$bundleName"
    }
}

if (-not (Test-Path $bundlePath)) {
    throw "Could not locate global animejs bundle '$bundleName'. Install globally with: npm.cmd i -g animejs"
}

$destFile = Join-Path $resolvedTarget $bundleName
Copy-Item -Path $bundlePath -Destination $destFile -Force

Write-Output "Copied: $bundlePath -> $destFile"
Write-Output ""
if ($Mode -eq "esm") {
    Write-Output "Snippet (ESM):"
    Write-Output "  <script type=`"module`">"
    Write-Output "    import { animate, createTimeline, stagger, spring } from './$bundleName';"
    Write-Output "  </script>"
} else {
    Write-Output "Snippet (UMD):"
    Write-Output "  <script src=`"./$bundleName`"></script>"
    Write-Output "  <script>"
    Write-Output "    const { animate, createTimeline, stagger, spring } = anime;"
    Write-Output "  </script>"
}
