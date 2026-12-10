import { useEffect, useMemo, useState } from 'react';

export type PwaInstallStrategy = 'native_prompt' | 'ios_safari' | 'android_manual' | 'in_app_browser';

interface BeforeInstallPromptEvent extends Event {
  readonly platforms: string[];
  readonly userChoice: Promise<{
    outcome: 'accepted' | 'dismissed';
    platform: string;
  }>;
  prompt(): Promise<void>;
}

export function usePwaInstall() {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [isInstallable, setIsInstallable] = useState(false);
  const [isInstalled, setIsInstalled] = useState(() => {
    if (typeof window === 'undefined') return false;
    return (
      window.matchMedia('(display-mode: standalone)').matches ||
      ('standalone' in window.navigator && Boolean((window.navigator as { standalone?: boolean }).standalone)) ||
      document.referrer.includes('android-app://')
    );
  });

  const { isIos, isAndroid, isMobile, isInAppBrowser } = useMemo(() => {
    if (typeof window === 'undefined') {
      return { isIos: false, isAndroid: false, isMobile: false, isInAppBrowser: false };
    }

    const userAgent = window.navigator.userAgent.toLowerCase();

    // 1. Kiểm tra môi trường hệ điều hành
    const isIosDevice = /iphone|ipad|ipod/.test(userAgent);
    const isAndroidDevice = /android/.test(userAgent);

    // 2. Kiểm tra in-app browser (Zalo, Facebook, Messenger, Instagram, TikTok...)
    const inApp = /fban|fbav|instagram|messenger|zalo|tiktok|bytedance|line|twitter|micromessenger/.test(userAgent);

    // 3. Kiểm tra thiết bị di động toàn diện (Universal Mobile / Tablet Detection)
    const isMobileUA = /android|iphone|ipad|ipod|blackberry|iemobile|opera mini|mobile|silk|kindle|fennec|lumia|samsung|huawei|xiaomi|redmi|oppo|realme|vivo/.test(
      userAgent
    );
    const hasTouch = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
    const isMobileViewport = window.matchMedia('(max-width: 1024px)').matches;
    const isMobileDetected = isMobileUA || (hasTouch && isMobileViewport);

    return {
      isIos: isIosDevice,
      isAndroid: isAndroidDevice,
      isMobile: isMobileDetected,
      isInAppBrowser: inApp,
    };
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;

    // 4. Lắng nghe sự kiện beforeinstallprompt (Chrome / Android / Edge / Samsung Internet / Cốc Cốc)
    const handleBeforeInstallPrompt = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      setIsInstallable(true);
    };

    // 5. Lắng nghe sự kiện appinstalled
    const handleAppInstalled = () => {
      setIsInstalled(true);
      setIsInstallable(false);
      setDeferredPrompt(null);
    };

    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
    window.addEventListener('appinstalled', handleAppInstalled);

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
      window.removeEventListener('appinstalled', handleAppInstalled);
    };
  }, []);

  const promptInstall = async (): Promise<boolean> => {
    if (!deferredPrompt) {
      return false;
    }

    try {
      await deferredPrompt.prompt();
      const choiceResult = await deferredPrompt.userChoice;
      if (choiceResult.outcome === 'accepted') {
        setIsInstalled(true);
        setIsInstallable(false);
        setDeferredPrompt(null);
        return true;
      }
      return false;
    } catch (error) {
      console.error('Lỗi khi kích hoạt cài đặt PWA:', error);
      return false;
    }
  };

  // Xác định chiến lược cài đặt tối ưu
  let installStrategy: PwaInstallStrategy = 'native_prompt';
  if (isInAppBrowser) {
    installStrategy = 'in_app_browser';
  } else if (isIos) {
    installStrategy = 'ios_safari';
  } else if (isAndroid && !isInstallable) {
    installStrategy = 'android_manual';
  }

  return {
    isMobile,
    isIos,
    isAndroid,
    isInAppBrowser,
    isInstallable,
    isInstalled,
    isStandalone: isInstalled,
    installStrategy,
    promptInstall,
  };
}
