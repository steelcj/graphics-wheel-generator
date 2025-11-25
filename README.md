# graphics-wheel-generator.git

## Description

The graphic wheel generator is able to create multilingual "wheels" as SVG files 

## Basic Wheel Generator Test

### Description

An initial working experiment. 

Functional be would need additional graphics and text alignment work, change angled section borders to spoke and so on.

allowed me to understand the issues at hand.

```bash
python generator.py --lang en --output emotion_wheel.svg
python generator.py --lang fr --output emotion_wheel_fr.svg
python generator.py --lang es --output emotion_wheel_fr.svg
```

Output examples:

![emotion_wheel](./basic/emotion_wheel.svg)

## ![emotion_wheel_es](./basic/emotion_wheel_es.svg)

![emotion_wheel_fr](./basic/emotion_wheel_fr.svg)

## Advanced Wheel Generator

Now that I understand the basics, I am going to build a fancier version that has a more flexible design. 


### Description

