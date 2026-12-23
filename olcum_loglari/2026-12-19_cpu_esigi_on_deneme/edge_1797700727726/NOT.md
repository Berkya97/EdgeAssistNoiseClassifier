# Bu kayıt 7.2 için kullanılmaz

19 Aralık 2026, 20.18. Yük programının ilk sürümünde yük iş parçacıkları, kendilerini oluşturan program iş parçacığının
önceliğini (Java 10, yaklaşık nice -8) devralıyordu; olması gereken varsayılan öncelikti (5, nice 0). Yük bu yüzden boru
hattından daha yüksek öncelikle çalıştı: çekirdek sayısını aşan düzeylerde (10 iş parçacığı ve üstü) baskı ve gecikme
gerçek eşit öncelikli yarışı göstermiyor, 12 iş parçacığı ve üstünde pencere başına süre 0,7–2,5 saniyeye çıktı.

Hata `app/src/androidTest` denetimiyle doğrulandı (programlı yükte öncelik [10, 10]) ve düzeltildi (her koşulda [5, 5]).
Ham loglar olduğu gibi duruyor. Bu kayıttan geçerli kalan bilgiler: geçiş zamanlaması (en çok 131 ms gecikme), ayar
dosyasının yazılıp geri yüklenmesi, kayıp pencere olmaması (kuyruk 8,4 saniyeye kadar çıktı ama hiçbir pencere atlanmadı).
