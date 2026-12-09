import 'dart:math' as math;

import 'package:flutter/material.dart';

/// App-owned popups share a screen-relative cap; parents may constrain further.
double appPopupMaxHeight(BuildContext context) =>
    MediaQuery.sizeOf(context).height * 2 / 3;

/// Use the portrait width in either orientation; small windows can shrink it.
double appPopupMaxWidth(
  BuildContext context, {
  double horizontalInset = 0,
  double maxWidth = 480,
}) => math.min(
  maxWidth,
  math.max(0.0, MediaQuery.sizeOf(context).shortestSide - horizontalInset * 2),
);
