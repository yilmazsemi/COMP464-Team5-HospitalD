Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "🏥 Hospital-D Test Suite Started" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

$tests = @(
    "test_db_ops.py",
    "test_stock_logic.py",
    "load_test_stockms.py",
    "test_event_producer.py",
    "test_event_consumer.py",
    "test_alert_logic.py",
    "test_f3_scenarios.py",
    "test_soap_client.py",
    "load_test_soap.py",
    "benchmark_report.py"
)

foreach ($test in $tests) {
    Write-Host ""
    Write-Host "▶ Running $test" -ForegroundColor Yellow
    Write-Host "------------------------------------------"
    
    python $test
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Test failed: $test" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "✅ ALL TESTS COMPLETED SUCCESSFULLY" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
