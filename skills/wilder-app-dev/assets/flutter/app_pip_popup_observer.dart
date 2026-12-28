import 'dart:async';
import 'package:flutter/widgets.dart';

/// The Android PiP window renders the activity, including Navigator's overlay.
/// Cancel transient routes with a null result without popping their owner page.
class AppPipPopupObserver extends NavigatorObserver {
  Route<dynamic>? _top;
  final _previewOnly = ValueNotifier(false);

  bool get previewOnly => _previewOnly.value;

  static AppPipPopupObserver? of(NavigatorState? navigator) =>
      navigator?.widget.observers.whereType<AppPipPopupObserver>().firstOrNull;

  // A route can still be painting its reverse transition after didChangeTop.
  // Suppress both of its overlay entries before the small window is laid out.
  static Widget hideInPreview(NavigatorState? navigator, Widget child) {
    final observer = of(navigator);
    if (observer == null) return child;
    return ValueListenableBuilder<bool>(
      valueListenable: observer._previewOnly,
      child: child,
      builder: (_, hidden, child) => hidden ? const SizedBox.shrink() : child!,
    );
  }

  void setPreviewOnly(bool value) {
    _previewOnly.value = value;
    if (value) _dismissPopup();
  }

  @override
  void didChangeTop(Route<dynamic> topRoute, Route<dynamic>? previousTopRoute) {
    _top = topRoute;
    if (_previewOnly.value) _dismissPopup();
  }

  void _dismissPopup() {
    final route = _top;
    if (route is! PopupRoute) return;
    // Observer callbacks can run while the Navigator is locked. Removing the
    // top popup also handles stacked popups through the next didChangeTop.
    scheduleMicrotask(() {
      if (_previewOnly.value &&
          route.isCurrent &&
          route.navigator == navigator) {
        navigator?.removeRoute(route);
      }
    });
  }
}
