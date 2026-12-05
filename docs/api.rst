API reference
=============

Application
-----------

.. automodule:: main
   :members:

Configuration
-------------

All pins, band limits and timing constants are in ``config.py``:

.. literalinclude:: ../src/config.py
   :language: python

FM tuner (Si4703, RDS)
----------------------

.. automodule:: drivers.si4703
   :members:

Display
-------

.. automodule:: drivers.display
   :members:

Rotary encoder
--------------

.. automodule:: drivers.rotary_encoder
   :members:

Encoder push-button
-------------------

.. automodule:: drivers.button
   :members:

Touch sensor
------------

.. automodule:: drivers.touch_sensor
   :members:

RGB LED
-------

.. automodule:: drivers.rgb_led
   :members:

SH1106 OLED driver (third-party)
--------------------------------

Taken unchanged from the MicroPython course labs (T. Frýza, BUT).

.. automodule:: drivers.sh1106
   :members: SH1106_I2C
